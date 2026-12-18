#!/usr/bin/env python3
"""Barra nome de projeto pessoal no que vai para o repositorio publico.

Os nomes vem do indice local (`condensed memory/projects/index.json`: pasta e
`repo:` de cada projeto) e do arquivo local e opcional
`condensed memory/projects/private-names.json`:

  {"aliases": ["nome do app"], "exceptions": ["palavra comum"]}

- `aliases`: nomes que nao aparecem no indice;
- `exceptions`: nomes do indice que podem aparecer.

Nenhum dos dois e versionado. O proprio vault e o plugin do dashboard sao
sempre permitidos, e nome do indice com menos de 5 letras e ignorado. A busca
nao diferencia maiusculas nem os separadores `-`, `_`, `.` e espaco.

Uso:
  python scripts/check_public_names.py --staged         linhas novas, caminhos e branch
  python scripts/check_public_names.py --message FILE   mensagem de commit
  python scripts/check_public_names.py --stdin          texto qualquer (titulo e descricao de PR)
  python scripts/check_public_names.py --install-hooks  liga a checagem nos commits deste clone

Sai com 1 quando encontra um nome e com 2 quando nao consegue checar. Sem o
indice (clone novo), avisa e libera.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from detect_project import configure_output, main_clone_of, normalize_project_name

PROJECTS_RELATIVE = Path("condensed memory") / "projects"
INDEX_FILE = "index.json"
PRIVATE_NAMES_FILE = "private-names.json"
PUBLIC_PROJECTS = ("agent_obsidian", "dashboard_agent_obsidian")
MINIMUM_NAME_LENGTH = 5
SEPARATORS = r"[-_.\s]"
SCISSORS = "------------------------ >8 ------------------------"
HOOK_MARKER = "agent-obsidian: check_public_names"
HOOK_ARGUMENTS = {"pre-commit": "--staged", "commit-msg": '--message "$1"'}
HOOK_TEMPLATE = """#!/bin/sh
# {marker}
script="$(git rev-parse --show-toplevel)/scripts/check_public_names.py"
[ -f "$script" ] || exit 0
python="{python}"
[ -x "$python" ] || python=python
exec "$python" "$script" {arguments}
"""


class CheckError(Exception):
    pass


def main(argv=None, directory=None):
    configure_output()
    options = parse_arguments(argv)
    try:
        repository = Path(git(directory or Path.cwd(), "rev-parse", "--show-toplevel").strip())
        if options.install_hooks:
            return report_hooks(install_hooks(repository))
        names = private_names(main_clone_of(repository))
        if names is None:
            print("⚠️ Sem índice de projetos: checagem de nomes pessoais pulada "
                  "(python scripts/index_projects.py)", file=sys.stderr)
            return 0
        return report_findings(find_names(texts_to_check(options, repository), names))
    except (CheckError, OSError) as error:
        print(f"❌ Checagem de nomes pessoais não rodou: {error}", file=sys.stderr)
        return 2


def parse_arguments(argv):
    parser = argparse.ArgumentParser(description="Barra nome de projeto pessoal em conteúdo público.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--staged", action="store_true", help="linhas novas, caminhos e branch do commit")
    mode.add_argument("--message", metavar="FILE", help="arquivo com a mensagem de commit")
    mode.add_argument("--stdin", action="store_true", help="texto da entrada padrão")
    mode.add_argument("--install-hooks", action="store_true", help="instala os hooks do Git neste clone")
    return parser.parse_args(argv)


def private_names(vault):
    folder = vault / PROJECTS_RELATIVE
    index = read_json(folder / INDEX_FILE, list)
    if index is None:
        return None
    local = read_json(folder / PRIVATE_NAMES_FILE, dict) or {}
    allowed = {comparable(name) for name in (*PUBLIC_PROJECTS, *local.get("exceptions", []))}
    indexed = {name for entry in index for name in names_of(entry) if len(comparable(name)) >= MINIMUM_NAME_LENGTH}
    candidates = indexed | set(local.get("aliases", []))
    return sorted(name for name in candidates if comparable(name) and comparable(name) not in allowed)


def read_json(path, expected_type):
    if not path.exists():
        return None
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise CheckError(f"{path} não é JSON válido ({error})") from error
    if not isinstance(content, expected_type):
        raise CheckError(f"{path} não tem o formato esperado")
    return content


def names_of(entry):
    repository_name = entry.get("repo", "").rsplit("/", 1)[-1]
    return [name for name in (entry.get("name", ""), repository_name) if name]


def comparable(name):
    return re.sub(SEPARATORS, "", normalize_project_name(name))


def texts_to_check(options, repository):
    if options.staged:
        return staged_texts(repository)
    if options.message:
        return message_lines(Path(options.message).read_text(encoding="utf-8", errors="replace"))
    return numbered_lines("texto", sys.stdin.buffer.read().decode("utf-8", errors="replace"))


def staged_texts(repository):
    branch = git(repository, "branch", "--show-current").strip()
    paths = git(repository, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACR").split("\0")
    diff = git(repository, "-c", "core.quotepath=false", "diff", "--cached", "--unified=0", "--no-color",
               "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/")
    return [("branch", branch), *(("caminho", path) for path in paths if path), *added_lines(diff)]


def added_lines(diff):
    path, number, in_hunk = "", 0, False
    for line in diff.split("\n"):
        hunk = re.match(r"@@ -\S+ \+(\d+)", line)
        if line.startswith("diff --git "):
            in_hunk = False
        elif hunk:
            number, in_hunk = int(hunk.group(1)), True
        elif not in_hunk and line.startswith("+++ "):
            path = line[len("+++ b/"):].rstrip("\t")
        elif in_hunk and line.startswith("+"):
            yield f"{path}:{number}", line[1:]
            number += 1


def message_lines(message):
    kept = message.split(SCISSORS)[0]
    return [(place, line) for place, line in numbered_lines("mensagem", kept) if not line.startswith("#")]


def numbered_lines(label, text):
    return [(f"{label}:{number}", line) for number, line in enumerate(text.splitlines(), start=1)]


def find_names(texts, names):
    patterns = [(name, name_pattern(name)) for name in names]
    return [(place, name) for place, text in texts for name, pattern in patterns if pattern.search(text)]


def name_pattern(name):
    words = [re.escape(word) for word in re.split(SEPARATORS, name) if word]
    return re.compile(rf"(?<![^\W_]){f'{SEPARATORS}*'.join(words)}(?![^\W_])", re.IGNORECASE)


def report_findings(findings):
    if not findings:
        return 0
    print("❌ Nome de projeto pessoal em conteúdo público:", file=sys.stderr)
    for place, name in findings:
        print(f"  {place} → {name}", file=sys.stderr)
    print("Troque por um nome genérico (my_app). Se o nome pode aparecer, acrescente-o a `exceptions` em "
          f"{(PROJECTS_RELATIVE / PRIVATE_NAMES_FILE).as_posix()}", file=sys.stderr)
    return 1


def install_hooks(repository):
    if git_status(repository, "config", "--get", "core.hooksPath") == 0:
        raise CheckError("core.hooksPath está configurado; chame o script a partir dos seus hooks")
    folder = repository / git(repository, "rev-parse", "--git-path", "hooks").strip()
    folder.mkdir(parents=True, exist_ok=True)
    return {name: write_hook(folder / name, arguments) for name, arguments in HOOK_ARGUMENTS.items()}


def write_hook(path, arguments):
    if path.exists() and HOOK_MARKER not in path.read_text(encoding="utf-8", errors="replace"):
        return False
    content = HOOK_TEMPLATE.format(marker=HOOK_MARKER, python=Path(sys.executable).as_posix(), arguments=arguments)
    path.write_bytes(content.encode("utf-8"))
    path.chmod(0o755)
    return True


def report_hooks(hooks):
    for name, written in hooks.items():
        print(f"✅ {name} instalado" if written else f"⚠️ {name} já existe e não foi alterado")
    return 0 if all(hooks.values()) else 1


def git(directory, *arguments):
    result = run_git(directory, *arguments)
    if result.returncode != 0:
        raise CheckError(result.stderr.decode("utf-8", errors="replace").strip() or f"git {arguments[0]} falhou")
    return result.stdout.decode("utf-8", errors="replace")


def git_status(directory, *arguments):
    return run_git(directory, *arguments).returncode


def run_git(directory, *arguments):
    return subprocess.run(["git", "-C", str(directory), *arguments], capture_output=True)


if __name__ == "__main__":
    sys.exit(main())
