#!/usr/bin/env python3
"""Imprime o nome normalizado do projeto atual.

O nome e o basename do diretorio, em lowercase, com hifens e espacos trocados
por underscore — o mesmo nome do arquivo de memoria de projeto
(`condensed memory/projects/{projeto}.md`). Numa `git worktree` (`.git` e
arquivo) o basename e o do clone principal, nao o da pasta da worktree; sem Git
ou com erro do Git, vale o basename da propria pasta, com aviso no stderr.

Uso:
  python scripts/detect_project.py [--dir CAMINHO]

Somente leitura: nao cria nem altera arquivo.
"""

import argparse
import subprocess
import sys
from pathlib import Path


def detect_project(directory):
    folder = Path(directory).resolve()
    return normalize_project_name(main_clone_of(folder).name)


def is_worktree(folder):
    return (Path(folder) / ".git").is_file()


def main_clone_of(folder):
    if not is_worktree(folder):
        return folder
    common = git_common_dir(folder)
    if common is None or common.name != ".git":
        return folder
    return common.parent


def git_common_dir(folder):
    try:
        result = subprocess.run(
            ["git", "-C", str(folder), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, encoding="utf-8", timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        warn_folder_fallback(folder, str(error))
        return None
    if result.returncode != 0 or not result.stdout.strip():
        warn_folder_fallback(folder, result.stderr.strip() or f"git saiu com {result.returncode}")
        return None
    return Path(result.stdout.strip())


def warn_folder_fallback(folder, reason):
    print(
        f"⚠️ {folder} é uma git worktree, mas o Git não achou o clone principal ({reason}); "
        "usando o nome da própria pasta",
        file=sys.stderr,
    )


def normalize_project_name(name):
    return name.lower().replace("-", "_").replace(" ", "_")


def main():
    configure_output()
    parser = argparse.ArgumentParser(description="Imprime o nome normalizado do projeto.")
    parser.add_argument("--dir", default=".", help="diretorio do projeto (padrao: diretorio atual)")
    args = parser.parse_args()

    project = detect_project(args.dir)
    if not project:
        print(f"❌ Não foi possível detectar o projeto em {args.dir}", file=sys.stderr)
        return 1
    print(project)
    return 0


def configure_output():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
