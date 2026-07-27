#!/usr/bin/env bash
# seed.sh — load data/movies.ndjson into the "movies" index.
#
# STATUS: half-finished. The previous intern left before making it work.
# Two things are wrong / missing:
#   1. movies.ndjson contains plain documents, one JSON per line.
#      The _bulk endpoint does NOT accept that format as-is (see Course 1,
#      slide "Loading data at scale").  Build a valid bulk body from it.
#   2. The curl invocation below contains one classic mistake that mangles
#      the body it sends. Find it.
#
# When it works:  curl -s 'localhost:9200/movies/_count'  -> {"count":10000,...}
set -euo pipefail

ES="localhost:9200"
DATA="$(dirname "$0")/../data/movies.ndjson"
BULK_FILE="$(mktemp)"

# ------------------------------------------------------------------
# TODO (mission 2): transform "$DATA" into a valid _bulk body
# written to "$BULK_FILE".
#
#   ... your transformation here ...
# ------------------------------------------------------------------

curl -s -XPOST "$ES/_bulk" \
     -H 'Content-Type: application/x-ndjson' \
     -d "@$BULK_FILE" \
  | python3 -c 'import json,sys; r=json.load(sys.stdin); print("errors:", r["errors"], "items:", len(r.get("items",[])))'

rm -f "$BULK_FILE"
