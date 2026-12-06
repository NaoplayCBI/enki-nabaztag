#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT/gateway"
exec uv run --no-sync python "$ROOT/scripts/supervise.py" status
