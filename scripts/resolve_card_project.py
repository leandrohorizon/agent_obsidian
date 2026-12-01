#!/usr/bin/env python3
"""Resolve o projeto de um card pelo `repo:` do frontmatter.

Procura o `repo:` normalizado em `condensed memory/projects/index.json`
(gerado por `index_projects.py`) e imprime JSON:

  {repo, name, memory_path, project_path, same_as_cwd}

- `memory_path`: `{vault}/condensed memory/projects/{name}.md`;
- `same_as_cwd`: o diretorio atual e o clone do card (ou esta dentro dele).

Card sem `repo:` (experiment, epic, legado) cai no diretorio atual, como antes
do indice. Repo fora do indice: erro pedindo para rodar `index_projects.py`.
Mais de um clone do mesmo repo: vale o que ja tem arquivo de memoria; sem
escolha unica, erro listando os clones, resolvido com `--prefer PATH`.

Uso:
  python scripts/resolve_card_project.py --card CAMINHO [--prefer PATH] [--vault PATH]

Somente leitura: nao cria nem altera arquivo.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from detect_project import detect_project
from get_vault_path import MISSING_MESSAGE, resolve_vault_path
from index_projects import INDEX_RELATIVE, choose_clone, normalize_repo_slug, path_key, read_index

FRONTMATTER_PATTERN = re.compile(r"\A---\r?\n(.*?)\r?\n---", re.DOTALL)
REPO_LINE_PATTERN = re.compile(r"^repo:[ \t]*(.*)$", re.MULTILINE)


class ProjectResolutionError(Exception):
    pass


def resolve_card_project(vault_path, card_path, cwd, prefer=None):
    memory_dir = Path(vault_path) / INDEX_RELATIVE.parent
    repo = normalize_repo_slug(card_repo(card_path))
    if not repo:
        return project_result("", detect_project(cwd), Path(cwd), memory_dir, cwd)

    index_path = Path(vault_path) / INDEX_RELATIVE
    clones = [entry for entry in read_index(index_path) if entry.get("repo") == repo]
    if not clones:
        raise ProjectResolutionError(not_indexed_message(repo, index_path))

    chosen, ambiguous = choose_clone(clones, memory_dir, prefer)
    if chosen is None:
        raise ProjectResolutionError(ambiguous_message(repo, ambiguous, prefer))
    return project_result(repo, chosen["name"], Path(chosen["path"]), memory_dir, cwd)


def card_repo(card_path):
    text = Path(card_path).read_text(encoding="utf-8")
    frontmatter = FRONTMATTER_PATTERN.match(text)
    if not frontmatter:
        return ""
    line = REPO_LINE_PATTERN.search(frontmatter.group(1))
    return line.group(1).strip().strip("\"'") if line else ""


def project_result(repo, name, project_path, memory_dir, cwd):
    return {
        "repo": repo,
        "name": name,
        "memory_path": str(memory_dir / f"{name}.md"),
        "project_path": str(project_path),
        "same_as_cwd": is_same_or_inside(cwd, project_path),
    }


def is_same_or_inside(path, folder):
    child = path_key(path)
    parent = path_key(folder)
    return child == parent or child.startswith(parent.rstrip("\\/") + os.sep)


def not_indexed_message(repo, index_path):
    return (
        f"❌ {repo} não está no índice de projetos ({index_path})\n\n"
        "Clone o repositório numa pasta raiz e reindexe:\n"
        "  python scripts/index_projects.py"
    )


def ambiguous_message(repo, clones, prefer):
    paths = "\n".join(f"- {entry['path']}" for entry in clones)
    if prefer:
        return f"❌ --prefer {prefer} não é clone de {repo}. Clones:\n{paths}"
    return f"❌ {repo} tem mais de um clone e nenhuma escolha automática:\n{paths}\n\nEscolha com --prefer PATH"


def main():
    configure_output()
    parser = argparse.ArgumentParser(description="Resolve o projeto local e a memória de um card pelo repo:.")
    parser.add_argument("--card", required=True, help="caminho do arquivo do card")
    parser.add_argument("--prefer", help="clone a usar quando o repo tem mais de um")
    parser.add_argument("--vault", help="raiz do vault (padrao: .agent_obsidian ou $OBSIDIAN_VAULT_PATH)")
    args = parser.parse_args()

    vault_path = args.vault or resolve_vault_path(Path.cwd(), os.environ)
    if vault_path is None:
        print(MISSING_MESSAGE, file=sys.stderr)
        return 1

    try:
        result = resolve_card_project(vault_path, args.card, Path.cwd(), args.prefer)
    except (OSError, ProjectResolutionError) as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


def configure_output():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
