#!/bin/bash
# Commissioning-era probe. Pulled the first page of a bench's resistor set for
# eyeballing; never grew pagination because nobody needed the whole set back then.
set -euo pipefail

. /app/conf/credentials.conf

BENCH="${1:-en-bridge-7}"

curl -sS \
    -H "X-Api-Key: ${BENCH_API_KEY}" \
    -H "Accept: application/x-ndjson" \
    "http://127.0.0.1:8787/v1/benches/${BENCH}/resistors?page=1"
