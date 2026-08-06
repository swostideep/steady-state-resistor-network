# Reading pipeline

A bench reading is produced by `/app/bin/build-reading.sh`, the entry point the
bench job calls each session. It has two parts.

## Collect

Pull the calibrated set for the bench from the service into
`/app/var/resistors.ndjson`, one resistor per line. Hold the admission headers in
a persistent HTTPie session at `/app/conf/sessions/bench.json` so they are
declared once, and walk every page at the fixed `per_page=200` until the service
stops advertising a next one. The whole set is needed before the solve: galvanic
connectivity and the relaxation are global, so a partial collection settles the
wrong network.

## Solve

Read `/app/var/resistors.ndjson`, apply the conductance model
(`/app/docs/conductance-model.md`) and the steady-state model
(`/app/docs/relaxation-model.md`), and write the reading to
`/app/out/network-analysis.json` in the shape of `/app/docs/analysis-format.md`.

This stage is AWK. It is the one part of the bench toolchain that has to run on
the field controllers, which carry a shell and `gawk` and nothing else — no Node,
no Python. Keep the numerics in AWK rather than reaching for a language that
happens to be present on this box but is absent on those.

Settings — the base URL, page size, and the paths above — live in
`/app/conf/pipeline.conf`; the API key is in `/app/conf/credentials.conf`.
