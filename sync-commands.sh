#!/bin/bash
# Publica commands/*.md como Agent Skills: ver scripts/sync_skills.py.
# Uso: ./sync-commands.sh [claude|copilot|agents|all] [--remove-legacy]
set -e
for PYTHON in python3 python; do
    "$PYTHON" -c "" 2>/dev/null && break
done
PYTHONIOENCODING=utf-8 exec "$PYTHON" "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scripts/sync_skills.py" "$@"
