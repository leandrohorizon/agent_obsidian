#!/usr/bin/env python3
"""Imprime o caminho do vault Obsidian.

Prioridade: `vault_path` do `.agent_obsidian` no diretorio atual, depois
`$OBSIDIAN_VAULT_PATH`. Sem nenhuma das duas, sai com codigo 1 e a orientacao
no stderr.

Uso:
  python scripts/get_vault_path.py

Somente leitura: nao cria nem altera arquivo.
"""

import json
import os
import sys
from pathlib import Path

STATE_FILE = ".agent_obsidian"
MISSING_MESSAGE = """❌ Vault path não configurado

Configure usando uma das opções:
1. Execute /start-card para criar .agent_obsidian automaticamente
2. Defina: export OBSIDIAN_VAULT_PATH="/caminho/para/vault\""""


def resolve_vault_path(directory, environ):
    return state_vault_path(Path(directory)) or environ.get("OBSIDIAN_VAULT_PATH", "").strip() or None


def state_vault_path(directory):
    state = read_state(directory / STATE_FILE)
    value = state.get("vault_path") if isinstance(state, dict) else None
    return value.strip() if isinstance(value, str) and value.strip() else None


def read_state(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def main():
    configure_output()
    vault_path = resolve_vault_path(Path.cwd(), os.environ)
    if vault_path is None:
        print(MISSING_MESSAGE, file=sys.stderr)
        return 1
    print(vault_path)
    return 0


def configure_output():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
