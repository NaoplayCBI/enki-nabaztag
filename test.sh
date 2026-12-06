#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT/gateway"
uv lock --check
exec uv run --locked python "$ROOT/scripts/run_tests.py" "$@"
