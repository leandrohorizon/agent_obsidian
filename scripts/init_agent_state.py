#!/usr/bin/env python3
"""Cria ou repara o `.agent_obsidian` do diretorio atual.

Fonte unica do estado do projeto: `validate_agent_state()` em
`commands/lib/common.sh` delega a este script.

- Arquivo ausente ou JSON invalido: cria o estado padrao (version 2.0,
  `current_card: null`).
- `version` maior que 2.0: para com erro, sem alterar o arquivo.
- Outra `version` diferente de 2.0: migra `condensed_memory_path` para
  `condensed memory/projects/{projeto}.md`.
- `guidelines_path` diferente da pasta canonica: reescreve (auto-reparo).
- Remove as chaves obsoletas `code_guidelines_path` e `conduct_path`.
- Demais campos (`vault_path`, `current_card`) sao preservados.

Requer `$OBSIDIAN_VAULT_PATH`. Cada mudanca e anunciada no stderr.

Uso:
  python scripts/init_agent_state.py [--dir CAMINHO]
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from detect_project import detect_project
from get_vault_path import STATE_FILE, read_state

STATE_VERSION = "2.0"
OBSOLETE_KEYS = ("code_guidelines_path", "conduct_path")
MISSING_VAULT_MESSAGE = """❌ OBSIDIAN_VAULT_PATH não está definido
Configure: export OBSIDIAN_VAULT_PATH="/caminho/para/vault\""""


class NewerStateVersionError(Exception):
    def __init__(self, state_path, version):
        super().__init__(
            f"{state_path} é da versão {version}, mais nova que a suportada ({STATE_VERSION}). "
            "O arquivo não foi alterado; atualize o Agent Obsidian (git pull no vault)."
        )


def ensure_agent_state(directory, vault_path):
    state_path = Path(directory) / STATE_FILE
    expected = expected_paths(Path(directory), vault_path)
    state = read_state(state_path)

    if not isinstance(state, dict):
        write_state(state_path, default_state(vault_path, expected))
        return [".agent_obsidian criado"]
    if is_newer_than_supported(state.get("version")):
        raise NewerStateVersionError(state_path, state["version"])

    changes = repair_state(state, expected)
    if changes:
        write_state(state_path, state)
    return changes


def expected_paths(directory, vault_path):
    vault = Path(vault_path)
    project = detect_project(directory)
    return {
        "guidelines_path": str(vault / "guidelines"),
        "condensed_memory_path": str(vault / "condensed memory" / "projects" / f"{project}.md"),
    }


def default_state(vault_path, expected):
    return {
        "version": STATE_VERSION,
        "vault_path": vault_path,
        "guidelines_path": expected["guidelines_path"],
        "condensed_memory_path": expected["condensed_memory_path"],
        "current_card": None,
    }


def is_newer_than_supported(version):
    return version_numbers(version) > version_numbers(STATE_VERSION)


def version_numbers(version):
    match = re.match(r"\d+(\.\d+)*", str(version).strip())
    numbers = [int(part) for part in match.group().split(".")] if match else []
    while numbers and numbers[-1] == 0:
        numbers.pop()
    return numbers


def repair_state(state, expected):
    changes = []
    if state.get("version") != STATE_VERSION:
        state["version"] = STATE_VERSION
        state["condensed_memory_path"] = expected["condensed_memory_path"]
        changes.append(".agent_obsidian migrado para version 2.0 (novo layout de memória)")
    if not same_path(state.get("guidelines_path"), expected["guidelines_path"]):
        state["guidelines_path"] = expected["guidelines_path"]
        changes.append(".agent_obsidian atualizado com o path atual de guidelines")
    obsolete = [key for key in OBSOLETE_KEYS if key in state]
    if obsolete:
        for key in obsolete:
            del state[key]
        changes.append(".agent_obsidian limpo: paths por arquivo substituídos por guidelines_path")
    return changes


def same_path(stored, expected):
    if not isinstance(stored, str) or not stored:
        return False
    return os.path.normcase(os.path.normpath(stored)) == os.path.normcase(os.path.normpath(expected))


def write_state(path, state):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def main():
    configure_output()
    parser = argparse.ArgumentParser(description="Cria ou repara o .agent_obsidian do projeto.")
    parser.add_argument("--dir", default=".", help="raiz do projeto (padrao: diretorio atual)")
    args = parser.parse_args()

    vault_path = os.environ.get("OBSIDIAN_VAULT_PATH", "").strip()
    if not vault_path:
        print(MISSING_VAULT_MESSAGE, file=sys.stderr)
        return 1

    try:
        changes = ensure_agent_state(args.dir, vault_path)
    except NewerStateVersionError as error:
        print(f"❌ {error}", file=sys.stderr)
        return 1

    for change in changes:
        print(f"✅ {change}", file=sys.stderr)
    return 0


def configure_output():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
