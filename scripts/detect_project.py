#!/usr/bin/env python3
"""Imprime o nome normalizado do projeto atual.

O nome e o basename do diretorio, em lowercase, com hifens e espacos trocados
por underscore — o mesmo nome do arquivo de memoria de projeto
(`condensed memory/projects/{projeto}.md`).

Uso:
  python scripts/detect_project.py [--dir CAMINHO]

Somente leitura: nao cria nem altera arquivo.
"""

import argparse
import sys
from pathlib import Path


def detect_project(directory):
    return normalize_project_name(Path(directory).resolve().name)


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
