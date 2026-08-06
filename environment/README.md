# Bench network readings

Steady-state readings for the resistor network on bench `en-bridge-7`.

```
bin/                 entry points for taking a reading
conf/                credentials and reading settings
data/                a sample bench response, referenced by the API doc
docs/                the physical models and contracts
legacy/              commissioning-era scripts, kept for reference
services/bench/      the bench service: serves the calibrated resistor set
spec/                the network spec: terminals, source currents, sweep count
var/                 runtime state: the calibrated set, the request log
out/                 published readings
```

The bench holds a DC resistor network and serves its calibrated resistor set over
loopback; `bin/serve-bench.sh start` brings the service up and `docs/bench-api.md`
describes reading it off.

The reading drives the network to steady state and reports it. The conductance of
each resistor follows from `docs/conductance-model.md`; the potentials, currents
and dissipated power follow from `docs/relaxation-model.md`, driven by the
terminals and source currents in `spec/network-spec.json`; and the output shape is
`docs/analysis-format.md`. How the two stages fit together is
`docs/reading-pipeline.md`.

Field controllers solve the network with a shell and `gawk` only, which is why
that stage is written the way it is.
