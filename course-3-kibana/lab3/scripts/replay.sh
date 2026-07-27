#!/usr/bin/env bash
# Lab 3 — load the ShopFast week into Elasticsearch. See replay.py --help.
set -euo pipefail
exec python3 "$(dirname "$0")/replay.py" "$@"
