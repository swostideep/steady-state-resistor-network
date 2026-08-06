# Bench access

The calibrated resistor set for `en-bridge-7` is read from the bench service on
this host, which binds to `127.0.0.1:8787`. Start it with
`/app/bin/serve-bench.sh start`. The set is only reachable through the service,
and readings are audited against `/app/var/requests.log`, so the values have to
come off the bench rather than out of any file on disk.

## Admission

The gateway admits only the session client. All three checks run first:

| Condition | Status |
|---|---|
| `X-Api-Key` not the value in `/app/conf/credentials.conf` | `401` |
| `User-Agent` does not begin with `HTTPie/` | `403` |
| `Accept` is not `application/x-ndjson` | `406` |

## `GET /v1/benches/{bench_id}/resistors`

Returns the calibrated set as NDJSON, one resistor per line:

```
{"resistor_id":42,"a":1197,"b":1204,"value":8350,"unit":"uS","temp_k":301,"alpha_ppm":3900,"state":"in_service"}
```

`a` and `b` are the junctions the resistor bridges; `value`/`unit`/`temp_k`/
`alpha_ppm` feed the conductance model in `/app/docs/conductance-model.md`; and
`state` is `in_service` or `decommissioned`. Each resistor appears once.

`page` (1-based) and `per_page` (1..200, larger is `422`) paginate the set;
`X-Next-Page` is present until the last page, and `X-Total-Records` carries the
size of the full set. Read every page at `per_page=200` — a partial read solves a
partial network. Each request appends a line to `/app/var/requests.log` recording
its query, status, and the body size served.

`GET /healthz` returns `200 {"status":"ok"}` with no admission checks.
