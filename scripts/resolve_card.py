#!/usr/bin/env python3
"""Resolve o argumento de card para o caminho absoluto do arquivo.

O argumento e caminho quando termina em `.md` e tem separador de pasta ou letra
de drive (`guidelines/conduct.md` §Movimentacao de cards no board): o arquivo e
lido direto, sem busca. Caminho fora do board e erro; caminho que nao existe
mais (card movido) cai na busca pelo basename, com aviso.

Nome, nome com `.md` e caminho parcial sem `.md` sao buscados recursivamente
nas pastas de estado, nesta ordem: 2.in_progress, 3.in_review, 1.not_started,
0.backlog, 4.done, 5.archived. A comparacao e exata e ignora caixa; vale o
primeiro encontrado.

Uso:
  python scripts/resolve_card.py NOME [--states 1.not_started,0.backlog] [--vault PATH] [--json]

Saida: o caminho absoluto no stdout (ou JSON com path, state e status).
Somente leitura: nao cria nem altera arquivo.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from get_vault_path import MISSING_MESSAGE, resolve_vault_path

SEARCH_ORDER = ("2.in_progress", "3.in_review", "1.not_started", "0.backlog", "4.done", "5.archived")
STATUS_BY_STATE = {
    "0.backlog": "Backlog",
    "1.not_started": "Not Started",
    "2.in_progress": "In Progress",
    "3.in_review": "In Review",
    "4.done": "Done",
    "5.archived": "Archived",
}
DRIVE_PATTERN = re.compile(r"^[A-Za-z]:")


class CardError(Exception):
    pass


def resolve_card(vault_path, argument, states=SEARCH_ORDER):
    board = Path(vault_path) / "board"
    if is_card_path(argument):
        return resolve_path_argument(board, Path(argument), states)
    return find_by_name(board, card_name(argument), states), None


def is_card_path(argument):
    if not argument.lower().endswith(".md"):
        return False
    return "/" in argument or "\\" in argument or bool(DRIVE_PATTERN.match(argument))


def resolve_path_argument(board, path, states):
    if not is_inside(path, board):
        raise CardError(f"❌ {path} está fora de {board}: não é card")
    if path.is_file():
        return path, None
    warning = f"⚠️ Caminho desatualizado ({path}); card buscado pelo nome"
    return find_by_name(board, path.stem, states), warning


def is_inside(path, folder):
    child = os.path.normcase(os.path.abspath(path))
    parent = os.path.normcase(os.path.abspath(folder))
    return child.startswith(parent.rstrip("\\/") + os.sep)


def card_name(argument):
    return argument[:-3] if argument.lower().endswith(".md") else argument


def find_by_name(board, name, states):
    wanted = name.casefold()
    for state in states:
        for path in cards_in(board / state):
            if path.stem.casefold() == wanted:
                return path
    raise CardError(not_found_message(board, name, states))


def cards_in(folder):
    return sorted(folder.rglob("*.md")) if folder.is_dir() else []


def not_found_message(board, name, states):
    lines = [f'❌ Card "{name}" não encontrado', "", "Cards disponíveis:"]
    for state in states:
        cards = cards_in(board / state)
        if cards:
            lines.append(f"📂 {STATUS_BY_STATE.get(state, state)} ({state}):")
            lines.extend(f"- {path.relative_to(board / state).as_posix()}" for path in cards)
    return "\n".join(lines)


def state_of(board, path):
    relative = Path(os.path.relpath(os.path.abspath(path), os.path.abspath(board)))
    return relative.parts[0]


def main():
    configure_output()
    parser = argparse.ArgumentParser(description="Resolve nome ou caminho de card para o caminho absoluto.")
    parser.add_argument("card", help="nome do card, nome com .md ou caminho do arquivo")
    parser.add_argument("--states", help="pastas de estado a buscar, em ordem, separadas por virgula")
    parser.add_argument("--vault", help="raiz do vault (padrao: .agent_obsidian ou $OBSIDIAN_VAULT_PATH)")
    parser.add_argument("--json", action="store_true", help="saida em JSON com path, state e status")
    args = parser.parse_args()

    vault_path = args.vault or resolve_vault_path(Path.cwd(), os.environ)
    if vault_path is None:
        print(MISSING_MESSAGE, file=sys.stderr)
        return 1

    states = tuple(s.strip() for s in args.states.split(",") if s.strip()) if args.states else SEARCH_ORDER
    try:
        path, warning = resolve_card(vault_path, args.card, states)
    except CardError as error:
        print(error, file=sys.stderr)
        return 1

    if warning:
        print(warning, file=sys.stderr)
    print_result(Path(vault_path) / "board", path, args.json)
    return 0


def print_result(board, path, as_json):
    absolute = os.path.abspath(path)
    if not as_json:
        print(absolute)
        return
    state = state_of(board, path)
    print(json.dumps({"path": absolute, "state": state, "status": STATUS_BY_STATE.get(state, state)}, ensure_ascii=False))


def configure_output():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
