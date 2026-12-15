#!/bin/bash
# Instala ou atualiza o agent_obsidian e o plugin do dashboard: ver scripts/install.py.
# Uso: ./install.sh [--yes] [--dry-run]
set -e
for PYTHON in python3 python; do
    "$PYTHON" -c "" 2>/dev/null && break
done
PYTHONIOENCODING=utf-8 exec "$PYTHON" "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scripts/install.py" "$@"
