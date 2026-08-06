#!/bin/bash
set -euo pipefail

# Collects the calibrated resistor set and solves the network's steady state.
#
# Collection keeps the admission headers in an HTTPie session and walks slices
# until the bench stops advertising a next one. The solve is one gawk pass: it
# drops decommissioned resistors, normalises each survivor's magnitude to siemens
# and corrects it to its operating temperature, unions the survivors into galvanic
# groups, then holds the spec terminals at their pinned potentials and injects the
# spec's source currents while relaxing Kirchhoff's current law over the free
# nodes for the spec's sweep count, before reading off potentials, per-resistor
# currents, and dissipated power.

mkdir -p /app/bin /app/var /app/out /app/conf/sessions

cat > /app/bin/fetch-set.sh <<'FETCH'
#!/bin/bash
set -euo pipefail

. /app/conf/pipeline.conf
. /app/conf/credentials.conf

mkdir -p "$(dirname "$SESSION_FILE")" "$(dirname "$RECORD_STREAM")"
: > "$RECORD_STREAM"

URL="${BENCH_BASE}/v1/benches/${BENCH_ID}/resistors"
page=1

while : ; do
    resp=$(http --ignore-stdin --session="$SESSION_FILE" --print=hb GET "$URL" \
        "X-Api-Key:${BENCH_API_KEY}" \
        "Accept:application/x-ndjson" \
        "page==${page}" "per_page==${PER_PAGE}")

    headers=$(printf '%s\n' "$resp" | sed -n '1,/^[[:space:]]*$/p' | tr -d '\r')
    body=$(printf '%s\n' "$resp" | sed '1,/^[[:space:]]*$/d')

    status=$(printf '%s\n' "$headers" | head -1 | awk '{print $2}')
    if [ "$status" != "200" ]; then
        echo "page ${page} came back ${status}" >&2
        exit 1
    fi

    [ -n "$body" ] && printf '%s\n' "$body" >> "$RECORD_STREAM"

    next=$(printf '%s\n' "$headers" | awk 'tolower($1) == "x-next-page:" { print $2 }')
    [ -n "$next" ] || break
    page="$next"
done

echo "collected $(wc -l < "$RECORD_STREAM") resistors"
FETCH

cat > /app/bin/solve-network.awk <<'SOLVE'
# Normalises and temperature-corrects each in-service resistor, holds the spec
# terminals fixed, injects the spec source currents, and relaxes the steady-state
# node potentials of the network. Reads the calibrated set on ARGV; the spec
# (terminals, sources, reference temperature, sweep count) from SPEC.

function jint(s, key,   t) {
    if (match(s, "\"" key "\":-?[0-9]+")) { t = substr(s, RSTART, RLENGTH); sub(".*:", "", t); return t + 0 }
    return "NA"
}
function jstr(s, key,   t) {
    if (match(s, "\"" key "\":\"[^\"]*\"")) { t = substr(s, RSTART, RLENGTH); sub(".*:\"", "", t); sub("\"$", "", t); return t }
    return ""
}
function gref(unit, value) {
    if (unit == "uS") return value / 1000000.0
    if (unit == "mS") return value / 1000.0
    return 1000.0 / value          # mohm
}
function find(x,   r, y, z) {
    r = x; while (parent[r] != r) r = parent[r]
    y = x; while (parent[y] != y) { z = parent[y]; parent[y] = r; y = z }
    return r
}
function join(a, b,   ra, rb) {
    ra = find(a); rb = find(b)
    if (ra == rb) return
    if (depth[ra] < depth[rb]) parent[ra] = rb
    else if (depth[ra] > depth[rb]) parent[rb] = ra
    else { parent[rb] = ra; depth[ra]++ }
}
function note(n) { if (!(n in parent)) { parent[n] = n; depth[n] = 0; nodes[n] = 1 } }

BEGIN {
    ITERS = 0; REF = 293.15
    section = ""
    while ((getline line < SPEC) > 0) {
        if (line ~ /"terminals"/) section = "term"
        else if (line ~ /"sources"/) section = "src"
        if (match(line, /"iteration_count"[ ]*:[ ]*[0-9]+/)) { t = substr(line, RSTART, RLENGTH); sub(/.*:[ ]*/, "", t); ITERS = t + 0 }
        if (match(line, /"reference_k"[ ]*:[ ]*-?[0-9.]+/)) { t = substr(line, RSTART, RLENGTH); sub(/.*:[ ]*/, "", t); REF = t + 0 }
        if (match(line, /"node"[ ]*:[ ]*[0-9]+/)) {
            t = substr(line, RSTART, RLENGTH); sub(/.*:[ ]*/, "", t); nd = t + 0
            if (section == "term" && match(line, /"potential_v"[ ]*:[ ]*-?[0-9.]+([eE][-+]?[0-9]+)?/)) {
                p = substr(line, RSTART, RLENGTH); sub(/.*:[ ]*/, "", p); term[nd] = p + 0; is_term[nd] = 1
            }
            if (section == "src" && match(line, /"current_a"[ ]*:[ ]*-?[0-9.]+([eE][-+]?[0-9]+)?/)) {
                p = substr(line, RSTART, RLENGTH); sub(/.*:[ ]*/, "", p); inject[nd] = p + 0
            }
        }
    }
    close(SPEC)
}

# One record per resistor; keep the in-service ones and build the network.
{
    st = jstr($0, "state")
    if (st != "in_service") next
    a = jint($0, "a"); b = jint($0, "b")
    if (a == "NA" || b == "NA") next
    m++
    rid[m] = jint($0, "resistor_id")
    ea[m] = a; eb[m] = b
    gr = gref(jstr($0, "unit"), jint($0, "value"))
    eg[m] = gr / (1.0 + jint($0, "alpha_ppm") * 0.000001 * (jint($0, "temp_k") - REF))
    note(a); note(b)
    gsum[a] += eg[m]; gsum[b] += eg[m]
    join(a, b)
}

END {
    PROCINFO["sorted_in"] = "@ind_num_asc"
    for (t in is_term) note(t)
    for (t in inject) note(t)

    for (n in nodes) {
        root = find(n)
        if (!(root in low) || n + 0 < low[root]) low[root] = n + 0
    }
    for (n in nodes) {
        cid[n] = low[find(n)]
        gnodes[cid[n]]++
        if (n in is_term) gdriven[cid[n]] = 1
    }
    for (i = 1; i <= m; i++) { c = cid[ea[i]]; gres[c]++; gcond[c] += eg[i] }

    # Jacobi relaxation with mixed boundary conditions: terminals pinned, source
    # currents injected at their nodes, free nodes start at 0.
    for (n in nodes) v[n] = (n in is_term) ? term[n] : 0.0
    for (sweep = 1; sweep <= ITERS; sweep++) {
        for (n in nodes) acc[n] = (n in inject) ? inject[n] : 0.0
        for (i = 1; i <= m; i++) {
            acc[ea[i]] += eg[i] * v[eb[i]]
            acc[eb[i]] += eg[i] * v[ea[i]]
        }
        for (n in nodes) {
            if (n in is_term) continue
            vnext[n] = (gsum[n] > 0) ? acc[n] / gsum[n] : 0.0
        }
        for (n in nodes) if (!(n in is_term)) v[n] = vnext[n]
    }

    node_count = 0; for (n in nodes) node_count++
    group_count = 0; driven_count = 0
    for (c in gnodes) { group_count++; if (c in gdriven) driven_count++ }

    total_power = 0.0
    for (i = 1; i <= m; i++) { dv = v[ea[i]] - v[eb[i]]; epow[i] = eg[i] * dv * dv; total_power += epow[i] }

    printf "{\n"
    printf "  \"bench_id\": \"%s\",\n", BENCH
    printf "  \"iteration_count\": %d,\n", ITERS

    printf "  \"nodes\": [\n"; first = 1
    for (n in nodes) {
        grounded = (cid[n] in gdriven) ? "true" : "false"
        if (!first) printf ",\n"; first = 0
        printf "    {\"node\": %d, \"potential_v\": %.12g, \"grounded\": %s, \"group_id\": %d}", n, v[n] + 0, grounded, cid[n]
    }
    printf "\n  ],\n"

    printf "  \"resistors\": [\n"; first = 1
    for (i = 1; i <= m; i++) {
        cur = eg[i] * (v[ea[i]] - v[eb[i]])
        if (!first) printf ",\n"; first = 0
        printf "    {\"resistor_id\": %d, \"a\": %d, \"b\": %d, \"conductance_s\": %.12g, \"current_a\": %.12g, \"power_w\": %.12g}", rid[i], ea[i], eb[i], eg[i], cur, epow[i]
    }
    printf "\n  ],\n"

    printf "  \"groups\": [\n"; first = 1
    for (c in gnodes) {
        driven = (c in gdriven) ? "true" : "false"
        if (!first) printf ",\n"; first = 0
        printf "    {\"group_id\": %d, \"node_count\": %d, \"resistor_count\": %d, \"driven\": %s, \"total_conductance_s\": %.12g}", c, gnodes[c], gres[c] + 0, driven, gcond[c] + 0
    }
    printf "\n  ],\n"

    printf "  \"totals\": {\"node_count\": %d, \"resistor_count\": %d, \"group_count\": %d, \"driven_group_count\": %d, \"total_power_w\": %.12g}\n", node_count, m, group_count, driven_count, total_power
    printf "}\n"
}
SOLVE

cat > /app/bin/build-reading.sh <<'BUILD'
#!/bin/bash
set -euo pipefail

. /app/conf/pipeline.conf

/app/bin/fetch-set.sh

mkdir -p "$(dirname "$ANALYSIS_JSON")"
gawk -v SPEC="$NETWORK_SPEC" -v BENCH="$BENCH_ID" \
     -f /app/bin/solve-network.awk "$RECORD_STREAM" > "$ANALYSIS_JSON"

echo "wrote $ANALYSIS_JSON"
BUILD

chmod 0755 /app/bin/fetch-set.sh /app/bin/build-reading.sh

/app/bin/serve-bench.sh start
/app/bin/build-reading.sh
