# Bench reading output

The reading is a single JSON object written to `/app/out/network-analysis.json`.
Every array is ordered, so two readings over the same calibrated set produce the
same bytes.

```
{
  "bench_id": "en-bridge-7",
  "iteration_count": 240,
  "nodes":     [ ... ],       ascending by "node"
  "resistors": [ ... ],       ascending by "resistor_id"
  "groups":    [ ... ],       ascending by "group_id"
  "totals": {
    "node_count":         0,
    "resistor_count":     0,
    "group_count":        0,
    "driven_group_count": 0,
    "total_power_w":      0.0
  }
}
```

`bench_id` and `iteration_count` are the spec's (`/app/spec/network-spec.json`).

## The network

The reading is computed over the in-service resistors. A resistor whose `state` is
`decommissioned` is an open circuit and is left out entirely; only `in_service`
resistors carry current. A junction is in the node set exactly when it is an
endpoint of at least one in-service resistor, or is named as a terminal or a
source in the spec.

## Nodes

One entry per node.

```
{
  "node": 1001,
  "potential_v": 5.0,          from /app/docs/relaxation-model.md
  "grounded": true,            in a group that contains a terminal
  "group_id": 1001
}
```

A terminal carries its pinned potential and `grounded` true. A node whose group
holds no terminal is floating: `potential_v` is `0.0` and `grounded` false.

## Resistors

One entry per in-service resistor, keyed by `resistor_id`.

```
{
  "resistor_id": 42,
  "a": 1001,
  "b": 1002,
  "conductance_s": 0.00835,    operating conductance (see conductance-model.md)
  "current_a": 0.0417,         g * (V(a) - V(b))
  "power_w": 0.000174          g * (V(a) - V(b))^2
}
```

## Groups

One entry per galvanically-connected group — the junctions reachable from one
another through in-service resistors. A group is labelled by the **smallest
junction identifier it contains**; every member carries that `group_id`.

```
{
  "group_id": 1001,
  "node_count": 121,
  "resistor_count": 140,       in-service resistors with both ends in the group
  "driven": true,              the group contains at least one terminal
  "total_conductance_s": 1.234 summed operating conductance of those resistors
}
```

`total_power_w` in `totals` is the sum of every resistor's `power_w`. Summing
`resistor_count` across the groups accounts for every in-service resistor, and
summing `node_count` for every node.
