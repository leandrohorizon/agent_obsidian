#!/usr/bin/env python3
"""Resolve o projeto de um card pelo `repo:` do frontmatter.

Se a pasta atual ja e checkout do repo do card (clone ou `git worktree`), ela
vence: `project_path` e o toplevel do checkout e o nome da memoria vem do clone
principal (`--git-common-dir`), nao do nome da worktree. Senao, procura o
`repo:` normalizado em `condensed memory/projects/index.json` (gerado por
`index_projects.py`). Imprime JSON:

  {repo, name, memory_path, project_path, same_as_cwd, unpublished}

- `memory_path`: `{vault}/condensed memory/projects/{name}.md`;
- `same_as_cwd`: o diretorio atual e o clone do card (ou esta dentro dele);
- `unpublished`: o clone tem a marca de repositorio ainda nao publicado
  (`git config agent-obsidian.publish pending`), lida sem acessar a rede.

Card sem `repo:` nao cai no diretorio atual: sai com codigo 3 e a lista de
projetos indexados, para o comando perguntar ao usuario de qual repositorio e o
card (`guidelines/conduct.md` §Carregamento de contexto do card). Experiment e
epic nao chamam este script. Repo fora do indice (projeto recem-clonado) ou com o clone indexado
que nao existe mais (movido, apagado): reindexa uma vez pelas
raizes do plugin e tenta de novo; so entao falha pedindo `index_projects.py
--root`. Mais de um clone do mesmo repo: vale o que ja tem arquivo de memoria;
sem escolha unica, erro listando os clones, resolvido com `--prefer PATH`.

Uso:
  python scripts/resolve_card_project.py --card CAMINHO [--prefer PATH] [--vault PATH]

Escreve somente o indice, e so quando o repo nao esta nele.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from detect_project import detect_project
from get_vault_path import MISSING_MESSAGE, resolve_vault_path
from index_projects import (
    INDEX_RELATIVE,
    ProjectIndexError,
    choose_clone,
    normalize_repo_slug,
    origin_url,
    path_key,
    read_index,
    refresh_index,
)

FRONTMATTER_PATTERN = re.compile(r"\A---\r?\n(.*?)\r?\n---", re.DOTALL)
REPO_LINE_PATTERN = re.compile(r"^repo:[ \t]*(.*)$", re.MULTILINE)
PUBLISH_MARKER_KEY = "agent-obsidian.publish"
PUBLISH_PENDING = "pending"


class ProjectResolutionError(Exception):
    exit_code = 1


class CardWithoutRepoError(ProjectResolutionError):
    exit_code = 3


def resolve_card_project(vault_path, card_path, cwd, prefer=None):
    memory_dir = Path(vault_path) / INDEX_RELATIVE.parent
    repo = normalize_repo_slug(card_repo(card_path))
    if not repo:
        raise CardWithoutRepoError(without_repo_message(card_path, Path(vault_path) / INDEX_RELATIVE))

    checkout = current_checkout(cwd, repo)
    if checkout:
        top, main_clone = checkout
        return project_result(repo, detect_project(main_clone), top, memory_dir, cwd)

    index_path = Path(vault_path) / INDEX_RELATIVE
    clones = clones_of(repo, index_path)
    reindexed = False
    if not clones:
        reindexed = reindex(vault_path)
        clones = clones_of(repo, index_path)
    if not clones:
        raise ProjectResolutionError(not_indexed_message(repo, index_path, reindexed))

    chosen, ambiguous = choose_clone(clones, memory_dir, prefer)
    if chosen is None:
        raise ProjectResolutionError(ambiguous_message(repo, ambiguous, prefer))
    return project_result(repo, chosen["name"], Path(chosen["path"]), memory_dir, cwd)


def current_checkout(cwd, repo):
    top = git_output(cwd, "rev-parse", "--show-toplevel")
    if not top or normalize_repo_slug(origin_url(Path(top))) != repo:
        return None
    common = git_output(top, "rev-parse", "--path-format=absolute", "--git-common-dir")
    main_clone = Path(common).parent if common else Path(top)
    return Path(os.path.abspath(top)), Path(os.path.abspath(main_clone))


def git_output(directory, *args):
    try:
        result = subprocess.run(
            ["git", "-C", str(directory), *args],
            capture_output=True, text=True, encoding="utf-8", timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def clones_of(repo, index_path):
    return [
        entry for entry in read_index(index_path)
        if entry.get("repo") == repo and Path(entry.get("path", "")).is_dir()
    ]


def reindex(vault_path):
    try:
        index_path, _, (added, changed, _) = refresh_index(vault_path, [])
    except ProjectIndexError:
        return False
    print(f"🔄 {index_path} reindexado: {len(added)} novas, {len(changed)} alteradas", file=sys.stderr)
    return True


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
        "unpublished": is_unpublished(project_path),
    }


def is_unpublished(project_path):
    return git_output(project_path, "config", "--get", PUBLISH_MARKER_KEY) == PUBLISH_PENDING


def is_same_or_inside(path, folder):
    child = path_key(path)
    parent = path_key(folder)
    return child == parent or child.startswith(parent.rstrip("\\/") + os.sep)


def without_repo_message(card_path, index_path):
    projects = sorted(
        {entry["name"] for entry in read_index(index_path) if entry.get("repo") and entry.get("name")}
    )
    listed = "\n".join(f"- {name}" for name in projects) or "- (índice vazio: rodar index_projects.py)"
    return (
        f"❓ Card sem repo: ({card_path})\n\n"
        "Perguntar ao usuário de qual repositório é o card. Projetos indexados:\n"
        f"{listed}"
    )


def not_indexed_message(repo, index_path, reindexed):
    cause = (
        "O índice foi refeito pelas raízes do plugin e o clone não está nelas."
        if reindexed else
        "Sem raízes no plugin dashboard-agent-obsidian, o índice não pôde ser refeito."
    )
    return (
        f"❌ {repo} não está no índice de projetos ({index_path})\n\n{cause}\n"
        "Clone o repositório numa pasta raiz, ou indexe a pasta onde ele está:\n"
        "  python scripts/index_projects.py --root /caminho/da/raiz"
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
    except ProjectResolutionError as error:
        print(error, file=sys.stderr)
        return error.exit_code
    except OSError as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


def configure_output():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
