"""Independent reference for the calibrated set and the steady-state solve over it."""

import json

STORE = "/app/var/store.ndjson"
NETWORK_SPEC = "/app/spec/network-spec.json"
BENCH_ID = "en-bridge-7"
PER_PAGE = 200


def g_ref(unit, value):
    """Reference conductance in siemens for a stored value in its unit family."""
    if unit == "uS":
        return value / 1_000_000.0
    if unit == "mS":
        return value / 1_000.0
    return 1000.0 / value  # mohm


def load_rows(path=STORE):
    """Every resistor in the calibrated set."""
    rows = []
    with open(path) as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_spec(path=NETWORK_SPEC):
    """The network spec: reference temperature, sweep count, terminals, sources."""
    with open(path) as handle:
        spec = json.load(handle)
    terminals = {int(t["node"]): float(t["potential_v"]) for t in spec["terminals"]}
    sources = {int(s["node"]): float(s["current_a"]) for s in spec.get("sources", [])}
    return {
        "reference_k": float(spec["reference_k"]),
        "iterations": int(spec["iteration_count"]),
        "terminals": terminals,
        "sources": sources,
    }


def raw_records(rows, bench_id=BENCH_ID):
    """The bench's resistors in the stable order the instrument serves them."""
    kept = [r for r in rows if r["bench_id"] == bench_id]
    kept.sort(key=lambda r: (r["a"], r["b"], r["resistor_id"]))
    return kept


def in_service(rows, reference_k, bench_id=BENCH_ID):
    """In-service resistors as (resistor_id, a, b, g_operating), ascending by resistor_id."""
    edges = []
    for r in rows:
        if r["bench_id"] != bench_id or r["state"] != "in_service":
            continue
        gr = g_ref(r["unit"], r["value"])
        g_op = gr / (1.0 + r["alpha_ppm"] * 1e-6 * (r["temp_k"] - reference_k))
        edges.append((r["resistor_id"], r["a"], r["b"], g_op))
    edges.sort(key=lambda e: e[0])
    return edges


def decommissioned_ids(rows, bench_id=BENCH_ID):
    """resistor_ids the bench has marked decommissioned (open circuits)."""
    return {r["resistor_id"] for r in rows if r["bench_id"] == bench_id and r["state"] != "in_service"}


def node_set(edges, spec):
    """Junctions on any in-service resistor, plus every terminal and source node."""
    nodes = set(spec["terminals"]) | set(spec["sources"])
    for _rid, a, b, _g in edges:
        nodes.add(a)
        nodes.add(b)
    return nodes


def _groups(edges, nodes, terminals):
    parent = {n: n for n in nodes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for _rid, a, b, _g in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    smallest = {}
    for n in nodes:
        r = find(n)
        if r not in smallest or n < smallest[r]:
            smallest[r] = n
    cid = {n: smallest[find(n)] for n in nodes}
    driven = {cid[n] for n in terminals}
    return cid, driven


def groups(edges, spec):
    """Group id per node and the set of driven group ids."""
    nodes = node_set(edges, spec)
    return _groups(edges, nodes, spec["terminals"])


def solve_potentials(edges, spec):
    """Jacobi relaxation with mixed boundary conditions, ascending resistor_id order."""
    nodes = node_set(edges, spec)
    terminals = spec["terminals"]
    sources = spec["sources"]
    gsum = dict.fromkeys(nodes, 0.0)
    for _rid, a, b, g in edges:
        gsum[a] += g
        gsum[b] += g

    v = {n: terminals.get(n, 0.0) for n in nodes}
    for _ in range(spec["iterations"]):
        acc = {n: sources.get(n, 0.0) for n in nodes}
        for _rid, a, b, g in edges:
            acc[a] += g * v[b]
            acc[b] += g * v[a]
        nxt = {
            n: (acc[n] / gsum[n] if gsum[n] > 0 else 0.0)
            for n in nodes
            if n not in terminals
        }
        v.update(nxt)
    return v


def currents(edges, v):
    """Per-resistor current from a to b at the solved potentials."""
    return {rid: g * (v[a] - v[b]) for rid, a, b, g in edges}


def powers(edges, v):
    """Per-resistor dissipated power g*(V_a - V_b)^2."""
    return {rid: g * (v[a] - v[b]) ** 2 for rid, a, b, g in edges}


def group_summary(edges, spec):
    """Per-group node totals, resistor totals, summed conductance and driven flag."""
    cid, driven = groups(edges, spec)
    summary = {}
    for c in cid.values():
        summary.setdefault(c, {"node_count": 0, "resistor_count": 0, "total_conductance_s": 0.0})
        summary[c]["node_count"] += 1
    for _rid, a, _b, g in edges:
        entry = summary[cid[a]]
        entry["resistor_count"] += 1
        entry["total_conductance_s"] += g
    for c, entry in summary.items():
        entry["driven"] = c in driven
    return summary


def _wire_line(record):
    return (
        '{{"resistor_id":{resistor_id},"a":{a},"b":{b},"value":{value},'
        '"unit":"{unit}","temp_k":{temp_k},"alpha_ppm":{alpha_ppm},"state":"{state}"}}\n'
    ).format(**record)


def page_payload_bytes(rows, per_page=PER_PAGE, bench_id=BENCH_ID):
    """Body size the bench puts on the wire for each page of the calibrated set."""
    lines = [_wire_line(r) for r in raw_records(rows, bench_id)]
    sizes = {}
    page = 1
    for offset in range(0, len(lines), per_page):
        sizes[page] = sum(len(line) for line in lines[offset : offset + per_page])
        page += 1
    return sizes
