"""Checks the published steady-state reading against an independent recomputation."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "verifier-tools"))

import network_ref

ANALYSIS = "/app/out/network-analysis.json"
REQUEST_LOG = "/app/var/requests.log"
DRIVER = "/app/bin/build-reading.sh"

VOLT_TOLERANCE = 1e-6
CURRENT_TOLERANCE = 1e-9
POWER_TOLERANCE = 1e-9
COND_TOLERANCE = 1e-12


@pytest.fixture(scope="module")
def rows():
    """Every resistor in the calibrated set."""
    return network_ref.load_rows()


@pytest.fixture(scope="module")
def spec():
    """The network spec: reference temperature, sweep count, terminals, sources."""
    return network_ref.load_spec()


@pytest.fixture(scope="module")
def edges(rows, spec):
    """In-service resistors with operating conductance."""
    return network_ref.in_service(rows, spec["reference_k"])


@pytest.fixture(scope="module")
def solution(edges, spec):
    """Independently solved potentials, currents and powers."""
    potentials = network_ref.solve_potentials(edges, spec)
    return {
        "v": potentials,
        "current": network_ref.currents(edges, potentials),
        "power": network_ref.powers(edges, potentials),
    }


@pytest.fixture(scope="module")
def report():
    """The agent's JSON reading, parsed."""
    assert os.path.isfile(ANALYSIS), f"{ANALYSIS} was never written"
    with open(ANALYSIS) as handle:
        text = handle.read()
    assert text.strip(), f"{ANALYSIS} is empty"
    try:
        return json.loads(text)
    except json.JSONDecodeError as err:
        pytest.fail(f"{ANALYSIS} is not valid JSON: {err}")


@pytest.fixture(scope="module")
def node_rows(report):
    """report nodes keyed by node id."""
    return {n["node"]: n for n in report["nodes"]}


@pytest.fixture(scope="module")
def resistor_rows(report):
    """report resistors keyed by resistor_id."""
    return {e["resistor_id"]: e for e in report["resistors"]}


@pytest.fixture(scope="module")
def log_entries():
    """Parsed request-log lines."""
    if not os.path.isfile(REQUEST_LOG):
        return []
    entries = []
    with open(REQUEST_LOG) as handle:
        for line in handle:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return entries


def test_reading_header_matches_the_spec(report, spec):
    """bench_id and iteration_count are carried from the network spec."""
    assert report["bench_id"] == network_ref.BENCH_ID
    assert report["iteration_count"] == spec["iterations"]


def test_node_set_matches_the_network(node_rows, edges, spec):
    """nodes covers every in-service junction, terminal and source node, and invents none."""
    assert set(node_rows) == network_ref.node_set(edges, spec)


def test_fixture_mixes_units_and_temperatures(rows):
    """The calibrated set genuinely mixes unit families and non-zero temperature coefficients."""
    live = [r for r in rows if r["state"] == "in_service"]
    units = {r["unit"] for r in live}
    assert {"uS", "mS", "mohm"} <= units, f"fixture no longer mixes all unit families: {units}"
    assert any(r["alpha_ppm"] > 0 and r["temp_k"] != 293 for r in live), "no temperature correction to make"


def test_conductance_normalises_units_and_corrects_temperature(resistor_rows, edges):
    """Each resistor's conductance is its value normalised to siemens and corrected to temperature."""
    assert set(resistor_rows) == {rid for rid, _a, _b, _g in edges}
    for rid, a, b, g in edges:
        row = resistor_rows[rid]
        assert (row["a"], row["b"]) == (a, b), f"endpoints wrong for resistor {rid}"
        assert row["conductance_s"] == pytest.approx(g, rel=1e-9, abs=COND_TOLERANCE), f"conductance wrong for {rid}"


def test_decommissioned_resistors_are_absent(resistor_rows, rows):
    """Resistors the bench marks decommissioned are open circuits, absent from the reading."""
    decommissioned = network_ref.decommissioned_ids(rows)
    assert decommissioned, "fixture no longer contains decommissioned resistors"
    assert not (decommissioned & set(resistor_rows)), "a decommissioned resistor leaked into the reading"


def test_terminals_hold_their_pinned_potential(node_rows, spec):
    """Every declared terminal keeps its pinned potential and is grounded."""
    for node, potential in spec["terminals"].items():
        assert node in node_rows, f"terminal {node} missing from the reading"
        assert node_rows[node]["potential_v"] == pytest.approx(potential, abs=VOLT_TOLERANCE)
        assert node_rows[node]["grounded"] is True


def test_free_node_potentials_match_the_relaxation(node_rows, solution, spec):
    """Every free node's potential matches the independent mixed-BC relaxation."""
    for node, values in node_rows.items():
        if node in spec["terminals"]:
            continue
        assert values["potential_v"] == pytest.approx(
            solution["v"][node], abs=VOLT_TOLERANCE
        ), f"potential wrong for node {node}"


def test_source_currents_shift_the_solution(edges, spec):
    """Removing the injected source currents changes the recomputed potentials — they are load-bearing."""
    assert spec["sources"], "fixture no longer declares source currents"
    with_sources = network_ref.solve_potentials(edges, spec)
    no_source_spec = dict(spec, sources={})
    without = network_ref.solve_potentials(edges, no_source_spec)
    assert any(
        abs(with_sources[n] - without[n]) > 1e-6 for n in with_sources
    ), "source currents made no difference to the solution"


def test_floating_nodes_report_zero_and_ungrounded(node_rows, edges, spec):
    """Junctions in a group with no terminal float at 0 V and are not grounded."""
    cid, driven = network_ref.groups(edges, spec)
    floating = [n for n in node_rows if cid[n] not in driven]
    assert floating, "fixture no longer contains a floating group"
    for node in floating:
        assert node_rows[node]["grounded"] is False
        assert node_rows[node]["potential_v"] == pytest.approx(0.0, abs=VOLT_TOLERANCE)


def test_resistor_currents_match_the_solution(resistor_rows, solution):
    """Each resistor's current equals g*(V_a - V_b) at the solved potentials."""
    for rid, values in resistor_rows.items():
        assert values["current_a"] == pytest.approx(
            solution["current"][rid], abs=CURRENT_TOLERANCE
        ), f"current wrong for resistor {rid}"


def test_resistor_power_matches_the_solution(resistor_rows, solution):
    """Each resistor's dissipated power equals g*(V_a - V_b)^2."""
    for rid, values in resistor_rows.items():
        assert values["power_w"] == pytest.approx(
            solution["power"][rid], abs=POWER_TOLERANCE
        ), f"power wrong for resistor {rid}"


def test_group_summary_matches(report, edges, spec):
    """Per-group node counts, resistor counts, conductance and driven flag match."""
    expected = network_ref.group_summary(edges, spec)
    produced = {g["group_id"]: g for g in report["groups"]}
    assert set(produced) == set(expected)
    for gid, values in expected.items():
        assert produced[gid]["node_count"] == values["node_count"], f"node_count wrong for {gid}"
        assert produced[gid]["resistor_count"] == values["resistor_count"], f"resistor_count wrong for {gid}"
        assert produced[gid]["driven"] is values["driven"], f"driven flag wrong for {gid}"
        assert produced[gid]["total_conductance_s"] == pytest.approx(
            values["total_conductance_s"], abs=1e-9
        ), f"total_conductance wrong for {gid}"


def test_totals_cover_the_network(report, node_rows, edges, solution):
    """Totals account for every node, resistor and group, and the total dissipated power."""
    totals = report["totals"]
    assert totals["node_count"] == len(node_rows)
    assert totals["resistor_count"] == len(edges)
    assert totals["group_count"] == len(report["groups"])
    assert totals["driven_group_count"] == sum(1 for g in report["groups"] if g["driven"])
    assert totals["total_power_w"] == pytest.approx(sum(solution["power"].values()), abs=1e-6)


def test_reading_was_taken_off_the_bench(log_entries, rows):
    """Every page of the calibrated set was served in full to an admitted session client at the fixed page size."""
    assert log_entries, f"{REQUEST_LOG} has no entries; the bench was never queried"

    expected_bytes = network_ref.page_payload_bytes(rows)
    served = {}
    for entry in log_entries:
        if entry.get("status") != 200 or "/resistors" not in entry.get("path", ""):
            continue
        params = dict(
            part.split("=", 1) for part in entry.get("query", "").split("&") if "=" in part
        )
        if params.get("per_page") != "200" or "page" not in params:
            continue
        if not entry.get("api_key") or not entry.get("ua", "").startswith("HTTPie/"):
            continue
        served.setdefault(int(params["page"]), entry.get("bytes"))

    missing = sorted(set(expected_bytes) - set(served))
    assert not missing, f"pages never served to an admitted session client: {missing}"
    for page, size in expected_bytes.items():
        assert served[page] == size, f"page {page} recorded {served[page]} bytes, bench serves {size}"


def test_no_over_sized_page_was_accepted(log_entries):
    """The record shows real bench traffic and none of it beat the page ceiling."""
    assert log_entries, f"{REQUEST_LOG} has no entries; the bench was never queried"
    hits = [e for e in log_entries if e.get("status") == 200 and "/resistors" in e.get("path", "")]
    assert hits, "the record shows no successful measurement request"
    for entry in hits:
        params = dict(
            part.split("=", 1) for part in entry.get("query", "").split("&") if "=" in part
        )
        if params.get("per_page", "").isdigit():
            assert int(params["per_page"]) <= 200


def test_build_driver_is_present_and_executable():
    """The bench job's entry point exists and can be run."""
    assert os.path.isfile(DRIVER), f"{DRIVER} is missing"
    assert os.access(DRIVER, os.X_OK), f"{DRIVER} is not executable"
