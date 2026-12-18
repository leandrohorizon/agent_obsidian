#!/usr/bin/env python3
"""Instala ou atualiza o agent_obsidian e o plugin dashboard-agent-obsidian.

Uso:
  python scripts/install.py [--yes] [--dry-run]

  --yes      não pergunta: aceita a gravação de OBSIDIAN_VAULT_PATH, os hooks
             da checagem de nomes e o trecho nas instruções gerais
  --dry-run  só mostra o plano, sem gravar nada

Passos: pré-requisitos, atualização do vault, OBSIDIAN_VAULT_PATH, skills,
plugin do dashboard (sempre de origin/main), habilitação no Obsidian, índice
de projetos, checagem de nomes pessoais nos commits do vault e instruções gerais
das ferramentas de IA. Cada passo é idempotente e o resumo final diz o que foi feito,
pulado e falhou.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import global_instructions
import sync_skills

VAULT_ENV_NAME = "OBSIDIAN_VAULT_PATH"
DASHBOARD_REPO_URL = "https://github.com/leandrohorizon/dashboard-agent-obsidian.git"
DASHBOARD_FOLDER = "dashboard-agent-obsidian"
DASHBOARD_REMOTE_BRANCH = "origin/main"
PLUGIN_ID = "dashboard-agent-obsidian"
PLUGIN_FILES = ("main.js", "manifest.json", "styles.css")
MINIMUM_NODE_MAJOR = 20
SETX_LIMIT = 1024
DEFAULT_BRANCH_CANDIDATES = ("main", "master")
REQUIRED_TOOLS = {
    "git": "instale em https://git-scm.com",
    "node": "instale Node 20+ em https://nodejs.org",
}

DONE = "feito"
SKIPPED = "pulado"
FAILED = "falhou"
PLANNED = "plano"


@dataclass
class Outcome:
    status: str
    detail: str


@dataclass
class Context:
    vault: Path
    home: Path
    variables: dict
    ask: object
    run: object
    write_variable: object
    dashboard_url: str = DASHBOARD_REPO_URL
    assume_yes: bool = False
    dry_run: bool = False
    results: list = field(default_factory=list)

    @property
    def dashboard_dir(self):
        return self.vault.parent / DASHBOARD_FOLDER

    @property
    def plugin_dir(self):
        return self.vault / ".obsidian" / "plugins" / PLUGIN_ID

    @property
    def community_plugins_file(self):
        return self.vault / ".obsidian" / "community-plugins.json"


def main(argv, variables=os.environ, ask=input, run=None, write_variable=None, home=None, vault=None,
         dashboard_url=DASHBOARD_REPO_URL):
    reconfigure_output()
    options = parse_arguments(argv)
    if options is None:
        print(__doc__)
        return 0 if any(arg in ("help", "-h", "--help") for arg in argv) else 2

    resolved_home = Path(home or variables.get("AGENT_OBSIDIAN_SYNC_HOME") or Path.home())
    context = Context(
        vault=Path(vault or Path(__file__).resolve().parent.parent),
        home=resolved_home,
        variables=variables,
        ask=ask,
        run=run or run_command,
        write_variable=write_variable or default_variable_writer(resolved_home),
        dashboard_url=dashboard_url,
        assume_yes=options["yes"],
        dry_run=options["dry_run"],
    )
    return install(context)


def install(context):
    print(f"Vault: {context.vault}" + (" (dry-run: nada será gravado)" if context.dry_run else ""))
    prerequisites = record(context, "Pré-requisitos", check_prerequisites(context))
    if prerequisites.status == FAILED:
        return print_summary(context)

    steps = (
        ("Vault", update_vault),
        ("OBSIDIAN_VAULT_PATH", ensure_vault_variable),
        ("Skills", sync_skill_files),
        ("Plugin do dashboard", install_dashboard),
        ("Plugin habilitado", enable_plugin),
        ("Índice de projetos", index_projects),
        ("Checagem de nomes", install_name_check),
        ("Instruções gerais", install_global_instructions),
    )
    for name, step in steps:
        record(context, name, guarded(step, context))
    return print_summary(context)


def record(context, name, outcome):
    context.results.append((name, outcome))
    print(f"[{outcome.status}] {name}: {outcome.detail}")
    return outcome


def guarded(step, context):
    try:
        return step(context)
    except Exception as error:
        return Outcome(FAILED, str(error))


def print_summary(context):
    print("\nResumo")
    for name, outcome in context.results:
        print(f"  {outcome.status:7} {name} — {outcome.detail}")
    failed = [name for name, outcome in context.results if outcome.status == FAILED]
    if failed:
        print(f"\nFalhou: {', '.join(failed)}")
        return 1
    if not context.dry_run:
        print("\nRecarregue o Obsidian (Ctrl+P > Reload app without saving) para carregar o plugin novo.")
    return 0


def check_prerequisites(context):
    missing = [f"{tool} ({hint})" for tool, hint in REQUIRED_TOOLS.items() if not shutil.which(tool)]
    if missing:
        return Outcome(FAILED, "faltando: " + "; ".join(missing))
    major = node_major_version(context)
    if major is None or major < MINIMUM_NODE_MAJOR:
        return Outcome(FAILED, f"Node {MINIMUM_NODE_MAJOR}+ necessário (instale em https://nodejs.org)")
    return Outcome(DONE, f"git, python e node {major} encontrados")


def node_major_version(context):
    code, output = context.run(["node", "--version"])
    found = re.match(r"v(\d+)", output)
    return int(found.group(1)) if code == 0 and found else None


def update_vault(context):
    vault = context.vault
    if not (vault / ".git").exists():
        return Outcome(SKIPPED, "o vault não é um repositório Git")
    if not git(context, vault, "remote")[1]:
        return Outcome(SKIPPED, "sem remote configurado")
    default_branch = default_branch_of(context, vault)
    current_branch = git(context, vault, "branch", "--show-current")[1]
    if default_branch is None or current_branch != default_branch:
        return Outcome(SKIPPED, f"fora da branch default (atual: {current_branch or 'detached'})")
    if git(context, vault, "status", "--porcelain")[1]:
        return Outcome(SKIPPED, "árvore com alterações; faça commit ou stash e rode de novo")
    if context.dry_run:
        return Outcome(PLANNED, f"git pull --ff-only em {default_branch}")
    code, output = git(context, vault, "pull", "--ff-only")
    if code != 0:
        return Outcome(FAILED, f"git pull --ff-only falhou: {output}")
    return Outcome(DONE, "git pull --ff-only")


def default_branch_of(context, repository):
    code, output = git(context, repository, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if code == 0 and output.startswith("origin/"):
        return output[len("origin/"):]
    for candidate in DEFAULT_BRANCH_CANDIDATES:
        if git(context, repository, "rev-parse", "--verify", "--quiet", f"refs/heads/{candidate}")[0] == 0:
            return candidate
    return None


def git(context, repository, *arguments):
    return context.run(["git", "-C", str(repository), *arguments])


def ensure_vault_variable(context):
    expected = str(context.vault)
    current = context.variables.get(VAULT_ENV_NAME)
    if current and same_path(current, expected):
        return Outcome(SKIPPED, "já aponta para este vault")
    reason = "não está definida" if not current else f"aponta para {current}"
    if context.dry_run:
        return Outcome(PLANNED, f"gravaria {VAULT_ENV_NAME}={expected} ({reason})")
    if not confirm(context, f"{VAULT_ENV_NAME} {reason}. Gravar {expected} de forma permanente?"):
        return Outcome(SKIPPED, "gravação recusada")
    return Outcome(DONE, context.write_variable(VAULT_ENV_NAME, expected))


def same_path(first, second):
    return os.path.normcase(os.path.abspath(first)) == os.path.normcase(os.path.abspath(second))


def confirm(context, question):
    if context.assume_yes:
        return True
    return context.ask(f"{question} [s/N] ").strip().lower() in ("s", "sim", "y", "yes")


def default_variable_writer(home):
    if sys.platform == "win32":
        return write_windows_variable
    return lambda name, value: write_shell_profile(home, name, value)


def write_windows_variable(name, value):
    if len(value) <= SETX_LIMIT:
        code, output = run_command(["setx", name, value])
        if code != 0:
            raise RuntimeError(f"setx falhou: {output}")
        return "gravada com setx (vale para novos terminais)"
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
    return "gravada no registro do usuário (valor maior que 1024 caracteres)"


def write_shell_profile(home, name, value):
    profile = home / (".zshrc" if os.environ.get("SHELL", "").endswith("zsh") else ".bashrc")
    line = f'export {name}="{value}"'
    existing = profile.read_text(encoding="utf-8").splitlines() if profile.exists() else []
    pattern = re.compile(rf"^\s*export\s+{name}=")
    kept = [text for text in existing if not pattern.match(text)]
    profile.write_text("\n".join(kept + [line]) + "\n", encoding="utf-8")
    return f"gravada em {profile} (abra um novo terminal)"


def sync_skill_files(context):
    if context.dry_run:
        return Outcome(PLANNED, "sincronizaria as skills (scripts/sync_skills.py)")
    variables = dict(context.variables)
    variables.setdefault("AGENT_OBSIDIAN_SYNC_HOME", str(context.home))
    if sync_skills.main([], variables, context.ask) != 0:
        return Outcome(FAILED, "sync_skills.py terminou com erro")
    return Outcome(DONE, "skills sincronizadas")


def install_dashboard(context):
    clone = context.dashboard_dir
    if context.dry_run:
        origin = "clonaria e " if not (clone / ".git").exists() else ""
        return Outcome(PLANNED, f"{origin}compilaria {DASHBOARD_REMOTE_BRANCH} de {clone} em worktree temporária "
                                f"e copiaria {', '.join(PLUGIN_FILES)} para {context.plugin_dir}")
    ensure_clone(context, clone)
    git_checked(context, clone, "fetch", "origin")
    build_folder = Path(tempfile.mkdtemp(prefix="agent-obsidian-dashboard-"))
    worktree = build_folder / "worktree"
    try:
        git_checked(context, clone, "worktree", "add", "--detach", str(worktree), DASHBOARD_REMOTE_BRANCH)
        build_plugin(context, worktree)
        copy_plugin_files(worktree, context.plugin_dir)
    finally:
        remove_worktree(context, clone, worktree, build_folder)
    return Outcome(DONE, f"plugin de {DASHBOARD_REMOTE_BRANCH} copiado para {context.plugin_dir}")


def ensure_clone(context, clone):
    if (clone / ".git").exists():
        return
    code, output = context.run(["git", "clone", context.dashboard_url, str(clone)])
    if code != 0:
        raise RuntimeError(f"git clone falhou: {output}")


def git_checked(context, repository, *arguments):
    code, output = git(context, repository, *arguments)
    if code != 0:
        raise RuntimeError(f"git {arguments[0]} falhou: {output}")
    return output


def build_plugin(context, worktree):
    for command in (["npm", "ci"], ["npm", "run", "build"]):
        code, output = context.run(command, cwd=str(worktree))
        if code != 0:
            raise RuntimeError(f"{' '.join(command)} falhou: {output[-500:]}")


def copy_plugin_files(worktree, plugin_dir):
    missing = [name for name in PLUGIN_FILES if not (worktree / name).is_file()]
    if missing:
        raise RuntimeError(f"a build não gerou: {', '.join(missing)}")
    plugin_dir.mkdir(parents=True, exist_ok=True)
    for name in PLUGIN_FILES:
        shutil.copy2(worktree / name, plugin_dir / name)


def remove_worktree(context, clone, worktree, build_folder):
    if worktree.exists():
        git(context, clone, "worktree", "remove", "--force", str(worktree))
    git(context, clone, "worktree", "prune")
    shutil.rmtree(build_folder, ignore_errors=True)


def enable_plugin(context):
    path = context.community_plugins_file
    enabled = read_enabled_plugins(path)
    if PLUGIN_ID in enabled:
        return Outcome(SKIPPED, "já habilitado")
    if context.dry_run:
        return Outcome(PLANNED, f"acrescentaria {PLUGIN_ID} em {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([*enabled, PLUGIN_ID], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return Outcome(DONE, f"{PLUGIN_ID} acrescentado em {path}")


def read_enabled_plugins(path):
    if not path.exists():
        return []
    content = json.loads(path.read_text(encoding="utf-8") or "[]")
    if not isinstance(content, list):
        raise ValueError(f"{path} não é uma lista JSON")
    return content


def index_projects(context):
    if context.dry_run:
        return Outcome(PLANNED, "indexaria os projetos (scripts/index_projects.py)")
    script = context.vault / "scripts" / "index_projects.py"
    code, output = context.run([sys.executable, str(script), "--vault", str(context.vault)])
    if code != 0:
        return Outcome(FAILED, f"index_projects.py falhou: {output[-300:]}")
    return Outcome(DONE, output.splitlines()[0] if output else "índice gerado")


def install_name_check(context):
    if not (context.vault / ".git").exists():
        return Outcome(SKIPPED, "o vault não é um repositório Git")
    if context.dry_run:
        return Outcome(PLANNED, "ligaria a checagem de nomes pessoais nos commits do vault")
    if not confirm(context, "Barrar commits do vault que citem nomes dos seus projetos?"):
        return Outcome(SKIPPED, "checagem recusada")
    script = context.vault / "scripts" / "check_public_names.py"
    code, output = context.run([sys.executable, str(script), "--install-hooks"], cwd=str(context.vault))
    if code != 0:
        return Outcome(FAILED, output[-300:])
    return Outcome(DONE, "hooks pre-commit e commit-msg instalados")


def install_global_instructions(context):
    files = global_instructions.instruction_files(context.home, context.variables)
    block = global_instructions.build_block(context.vault)
    outdated = {tool: path for tool, path in files.items() if not global_instructions.is_current(path, block)}
    if not files:
        return Outcome(SKIPPED, "nenhuma ferramenta de IA encontrada")
    if not outdated:
        return Outcome(SKIPPED, f"trecho já atualizado em {', '.join(files)}")
    if context.dry_run:
        return Outcome(PLANNED, f"gravaria o trecho do vault nas instruções gerais de {', '.join(outdated)}")
    print(f"\n{block}\n")
    destinations = ", ".join(str(path) for path in outdated.values())
    if not confirm(context, f"Acrescentar o trecho acima em {destinations}? O resto dos arquivos não muda."):
        return Outcome(SKIPPED, "gravação recusada")
    for path in outdated.values():
        global_instructions.write_block(path, block)
    return Outcome(DONE, f"trecho gravado para {', '.join(outdated)}")


def run_command(command, cwd=None):
    resolved = [shutil.which(command[0]) or command[0], *command[1:]]
    try:
        completed = subprocess.run(resolved, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace")
    except OSError as error:
        return 127, str(error)
    return completed.returncode, (completed.stdout + completed.stderr).strip()


def parse_arguments(argv):
    if any(arg not in ("--yes", "--dry-run") for arg in argv):
        return None
    return {"yes": "--yes" in argv, "dry_run": "--dry-run" in argv}


def reconfigure_output():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
