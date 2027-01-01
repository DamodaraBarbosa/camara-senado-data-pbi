#!/usr/bin/env bash
# Usage: ./pbi test|run|build
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python="$root/.venv/bin/python"
[ -x "$python" ] || python=python3
exec "$python" "$root/scripts/pbi.py" "$@"
