#!/usr/bin/env python3
"""Gera o indice de projetos locais: `condensed memory/projects/index.json`.

O indice liga o `repo:` de um card ao clone local e ao arquivo de memoria de
projeto. Cada entrada e `{name, path, repo}`:

- `name`: `detect_project(pasta)`, o mesmo nome do arquivo de memoria;
- `path`: caminho absoluto da pasta;
- `repo`: `origin` normalizado para `host/owner/repo` (mesma regra de
  `normalize_repo_slug()` em `commands/lib/common.sh`); vazio quando a pasta
  nao e Git ou nao tem remote.

Raizes: `--root` (uma ou mais) ou, sem argumento, `roots`, `extraProjects` e
`excludedPaths` do plugin `dashboard-agent-obsidian`
(`{vault}/.obsidian/plugins/dashboard-agent-obsidian/data.json`). Todas as
pastas diretamente abaixo de cada raiz entram, menos as ocultas (`.x`) e
`node_modules`, como no plugin, e as `git worktree` (`.git` e arquivo), que nao
sao clones; arquivos soltos ficam de fora.

Uso:
  python scripts/index_projects.py [--root PATH ...] [--vault PATH]

Escrita atomica do indice; reporta entradas novas, alteradas e removidas e os
repositorios com mais de um clone sem escolha automatica.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from detect_project import detect_project
from get_vault_path import MISSING_MESSAGE, read_state, resolve_vault_path

INDEX_RELATIVE = Path("condensed memory") / "projects" / "index.json"
PLUGIN_SETTINGS_RELATIVE = Path(".obsidian") / "plugins" / "dashboard-agent-obsidian" / "data.json"
SKIPPED_DIRECTORIES = {"node_modules"}
MISSING_ROOT_MESSAGE = """❌ Nenhuma pasta raiz para indexar

Informe a pasta onde ficam os clones:
  python scripts/index_projects.py --root /caminho/para/workspace
ou configure `roots` no plugin dashboard-agent-obsidian."""


class ProjectIndexError(Exception):
    pass


def build_index(sources):
    directories = project_directories(sources)
    entries = [index_entry(directory) for directory in directories]
    return sorted(entries, key=lambda entry: (entry["name"], path_key(entry["path"])))


def project_directories(sources):
    excluded = {path_key(expand(path)) for path in sources.get("excluded", []) if path.strip()}
    found = {}
    for root in sources.get("roots", []):
        for directory in child_directories(expand(root)):
            found.setdefault(path_key(directory), directory)
    for extra in sources.get("extra", []):
        directory = expand(extra)
        if directory.is_dir():
            found.setdefault(path_key(directory), directory)
    return [
        directory for key, directory in found.items()
        if key not in excluded and not is_worktree(directory)
    ]


def is_worktree(directory):
    return (directory / ".git").is_file()


def child_directories(root):
    if not root.is_dir():
        return []
    return [
        child for child in root.iterdir()
        if child.is_dir() and not child.name.startswith(".") and child.name not in SKIPPED_DIRECTORIES
    ]


def index_entry(directory):
    return {"name": detect_project(directory), "path": str(directory), "repo": repo_slug(directory)}


def repo_slug(directory):
    if not (directory / ".git").exists():
        return ""
    return normalize_repo_slug(origin_url(directory)) or ""


def origin_url(directory):
    try:
        result = subprocess.run(
            ["git", "-C", str(directory), "remote", "get-url", "origin"],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def normalize_repo_slug(url):
    url = "".join((url or "").split())
    if not url:
        return None
    url = remove_suffix(url, ".git").rstrip("/")
    for prefix in ("git+", "ssh://", "https://", "http://", "git://", "git@"):
        url = remove_prefix(url, prefix)
    url = url.split("@", 1)[1] if "@" in url else url
    url = url.replace(":", "/", 1)
    if url.count("/") < 2:
        return None
    return url.lower()


def remove_prefix(text, prefix):
    return text[len(prefix):] if text.startswith(prefix) else text


def remove_suffix(text, suffix):
    return text[:-len(suffix)] if text.endswith(suffix) else text


def choose_clone(entries, memory_dir, prefer=None):
    if prefer:
        wanted = path_key(expand(prefer))
        chosen = [entry for entry in entries if path_key(entry["path"]) == wanted]
        return (chosen[0], []) if chosen else (None, entries)
    if len(entries) == 1:
        return entries[0], []
    with_memory = [entry for entry in entries if (Path(memory_dir) / f"{entry['name']}.md").is_file()]
    if len(with_memory) == 1:
        return with_memory[0], []
    return None, entries


def ambiguous_repos(entries, memory_dir):
    groups = {}
    for entry in entries:
        if entry["repo"]:
            groups.setdefault(entry["repo"], []).append(entry)
    return {
        repo: group for repo, group in groups.items()
        if len(group) > 1 and choose_clone(group, memory_dir)[0] is None
    }


def diff_index(previous, current):
    before = {path_key(entry["path"]): entry for entry in previous}
    after = {path_key(entry["path"]): entry for entry in current}
    added = [after[key] for key in after if key not in before]
    removed = [before[key] for key in before if key not in after]
    changed = [after[key] for key in after if key in before and before[key] != after[key]]
    return added, changed, removed


def read_sources(vault_path, roots):
    if roots:
        return {"roots": roots, "extra": [], "excluded": []}
    settings = read_state(Path(vault_path) / PLUGIN_SETTINGS_RELATIVE)
    if not isinstance(settings, dict):
        raise ProjectIndexError(MISSING_ROOT_MESSAGE)
    sources = {
        "roots": string_list(settings.get("roots")),
        "extra": string_list(settings.get("extraProjects")),
        "excluded": string_list(settings.get("excludedPaths")),
    }
    if not sources["roots"] and not sources["extra"]:
        raise ProjectIndexError(MISSING_ROOT_MESSAGE)
    return sources


def string_list(value):
    return [item for item in value if isinstance(item, str) and item.strip()] if isinstance(value, list) else []


def read_index(path):
    data = read_state(path)
    return data if isinstance(data, list) else []


def write_index(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def expand(path):
    return Path(os.path.abspath(os.path.expanduser(str(path).strip())))


def path_key(path):
    return os.path.normcase(os.path.abspath(str(path)))


def main():
    configure_output()
    parser = argparse.ArgumentParser(description="Gera condensed memory/projects/index.json.")
    parser.add_argument("--root", action="append", default=[], help="pasta raiz dos clones (repetivel)")
    parser.add_argument("--vault", help="raiz do vault (padrao: .agent_obsidian ou $OBSIDIAN_VAULT_PATH)")
    args = parser.parse_args()

    vault_path = args.vault or resolve_vault_path(Path.cwd(), os.environ)
    if vault_path is None:
        print(MISSING_MESSAGE, file=sys.stderr)
        return 1

    try:
        index_path, entries, diff = refresh_index(vault_path, args.root)
    except ProjectIndexError as error:
        print(error, file=sys.stderr)
        return 1

    report(index_path, entries, diff, ambiguous_repos(entries, index_path.parent))
    return 0


def refresh_index(vault_path, roots):
    sources = read_sources(vault_path, roots)
    index_path = Path(vault_path) / INDEX_RELATIVE
    previous = read_index(index_path)
    entries = build_index(sources)
    write_index(index_path, entries)
    return index_path, entries, diff_index(previous, entries)


def report(index_path, entries, diff, ambiguous):
    added, changed, removed = diff
    print(f"✅ {index_path}: {len(entries)} pastas")
    for label, group in (("➕ nova", added), ("✏️ alterada", changed), ("➖ removida", removed)):
        for entry in group:
            print(f"{label}: {entry['name']} — {entry['path']} — {entry['repo'] or '(sem repo)'}")
    for repo, group in ambiguous.items():
        paths = ", ".join(entry["path"] for entry in group)
        print(f"⚠️ {repo} tem {len(group)} clones sem escolha automática: {paths} — use --prefer no resolve_card_project.py")


def configure_output():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
