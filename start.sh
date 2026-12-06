#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT/gateway"
exec uv run python "$ROOT/scripts/supervise.py" start "$@"
