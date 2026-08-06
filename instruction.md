# Steady-state reading for bench en-bridge-7

The steady-state reading for the resistor network on bench `en-bridge-7` is due
and has never been taken — `/app/out/network-analysis.json` does not exist yet.

Drive the network to steady state and read it out. With the terminals in
`/app/spec/network-spec.json` pinned to their potentials and the spec's source
currents injected, the junction potentials settle to the solution of Kirchhoff's
current law. `/app/docs/relaxation-model.md` defines that solve, including the
sweep count, which is part of the reading rather than a convergence knob. Each
resistor's conductance is not read straight off the bench: it comes in mixed unit
families and at the temperature it was calibrated at, so it has to be normalised
to siemens and corrected to the reference temperature first —
`/app/docs/conductance-model.md` gives both. Decommissioned resistors are open
circuits.

The reading records each junction's potential, each resistor's current and
dissipated power, and the galvanically-connected groups, in the shape of
`/app/docs/analysis-format.md`. Junctions not tied to any terminal float at zero.

The calibrated values live on the bench, not on disk: `/app/bin/serve-bench.sh
start` brings the service up and `/app/docs/bench-api.md` covers reading them off
it. Set the job up to be repeatable — leave an executable
`/app/bin/build-reading.sh` that collects the set and writes the reading, and note
that the field controllers that replay it carry only a shell and `gawk`.
