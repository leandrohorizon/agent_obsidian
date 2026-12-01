#!/usr/bin/env python3
"""Publica os comandos de commands/*.md como Agent Skills ({nome}/SKILL.md).

Uso:
  python scripts/sync_skills.py [claude|copilot|agents|all] [--remove-legacy]

Destinos (base = $AGENT_OBSIDIAN_SYNC_HOME ou $HOME):
  claude   ~/.claude/skills   todos os campos do frontmatter
  copilot  ~/.copilot/skills  name, description, argument-hint, user-invocable,
                              disable-model-invocation
  agents   ~/.agents/skills   name, description (Gemini CLI e Codex)

Desenho: docs/agent_obsidian/investigations/universal-agent-skills.md no vault.
Os formatos antigos (~/.claude/commands, TOML do Gemini, ~/.agent_obsidian/skills)
só são apagados com confirmação: pergunta no terminal ou --remove-legacy.
"""

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ALL_FIELDS = None
TARGETS = {
    "claude": (".claude/skills", ALL_FIELDS),
    "copilot": (".copilot/skills", ("name", "description", "argument-hint", "user-invocable", "disable-model-invocation")),
    "agents": (".agents/skills", ("name", "description")),
}
TARGET_ALIASES = {"gemini": "agents"}

RETIRED_COMMANDS = ("get-vault-path", "detect-project", "resolve-card", "init-agent-state")
GENERATED_LIB_FILES = ("common.sh",)
RESERVED_NAMES = ("synced", "anthropic-skills")

NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
NAME_MAX_LENGTH = 64
DESCRIPTION_MAX_LENGTH = 1024
BODY_TOKEN_WARNING = 5000
CHARS_PER_TOKEN = 4

COMMANDS_DIR = Path(__file__).resolve().parent.parent / "commands"


class ValidationError(Exception):
    pass


@dataclass
class Command:
    name: str
    fields: list
    body: str

    @property
    def description(self):
        return field_value(self.fields, "description")


def main(argv, environ=os.environ, ask=input, commands_dir=COMMANDS_DIR):
    reconfigure_output()
    options = parse_arguments(argv)
    if options is None:
        print(__doc__)
        return 0 if any(arg in ("help", "-h", "--help") for arg in argv) else 2

    try:
        commands = load_commands(commands_dir)
        warnings = validate_commands(commands)
    except ValidationError as error:
        print(f"Erro: {error}\nNada foi gravado.")
        return 1

    home = Path(environ.get("AGENT_OBSIDIAN_SYNC_HOME") or Path.home())
    for warning in warnings:
        print(f"Aviso: {warning}")
    for target in options["targets"]:
        report = sync_target(home, target, commands)
        print(f"{target}: {report['written']} gravadas, {report['unchanged']} sem mudança, "
              f"{len(report['removed'])} aposentadas removidas — {home / TARGETS[target][0]}")

    remove_legacy(home, options["targets"], commands, confirm_legacy(options["remove_legacy"], ask))
    return 0


def reconfigure_output():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")


def parse_arguments(argv):
    remove_legacy_flag = "--remove-legacy" in argv
    positional = [arg for arg in argv if arg != "--remove-legacy"]
    if len(positional) > 1:
        return None
    target = TARGET_ALIASES.get(positional[0], positional[0]) if positional else "all"
    if target == "all":
        return {"targets": list(TARGETS), "remove_legacy": remove_legacy_flag}
    if target not in TARGETS:
        return None
    return {"targets": [target], "remove_legacy": remove_legacy_flag}


def load_commands(commands_dir):
    return [parse_command(path) for path in sorted(Path(commands_dir).glob("*.md"))]


def parse_command(path):
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    lines = text.split("\n")
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return Command(path.stem, [], text)
    closing = lines.index("---", 1)
    body = "\n".join(lines[closing + 1:]).lstrip("\n")
    return Command(path.stem, group_fields(lines[1:closing]), body)


def group_fields(lines):
    fields = []
    for line in lines:
        match = re.match(r"^([A-Za-z0-9_-]+):", line)
        if match:
            fields.append((match.group(1), [line]))
        elif fields:
            fields[-1][1].append(line)
    return fields


def field_value(fields, key):
    for name, lines in fields:
        if name == key:
            return lines[0].split(":", 1)[1].strip().strip("\"'")
    return ""


def validate_commands(commands):
    errors = []
    warnings = []
    seen_descriptions = {}
    for command in commands:
        errors.extend(name_errors(command))
        errors.extend(description_errors(command, seen_descriptions))
        estimated_tokens = len(command.body) // CHARS_PER_TOKEN
        if estimated_tokens > BODY_TOKEN_WARNING:
            warnings.append(f"{command.name}: corpo com ~{estimated_tokens} tokens, acima dos ~{BODY_TOKEN_WARNING} recomendados")
    if errors:
        raise ValidationError("\n  - " + "\n  - ".join(errors))
    return warnings


def name_errors(command):
    if any(key == "name" for key, _ in command.fields):
        return [f"{command.name}: `name` não fica no frontmatter; ele vem do nome do arquivo"]
    if len(command.name) > NAME_MAX_LENGTH or not NAME_PATTERN.match(command.name):
        return [f"{command.name}: nome fora da spec (1 a {NAME_MAX_LENGTH} caracteres em [a-z0-9-], sem hífen nas pontas nem duplo)"]
    if command.name in RESERVED_NAMES:
        return [f"{command.name}: nome reservado pelo Claude Code"]
    return []


def description_errors(command, seen_descriptions):
    description = command.description
    if not description:
        return [f"{command.name}: `description` ausente no frontmatter"]
    if len(description) > DESCRIPTION_MAX_LENGTH:
        return [f"{command.name}: `description` com {len(description)} caracteres (máximo {DESCRIPTION_MAX_LENGTH})"]
    if description in seen_descriptions:
        return [f"{command.name}: `description` igual à de {seen_descriptions[description]}"]
    seen_descriptions[description] = command.name
    return []


def sync_target(home, target, commands):
    folder, allowed_fields = TARGETS[target]
    destination = home / folder
    report = {"written": 0, "unchanged": 0, "removed": []}
    for command in commands:
        if write_if_changed(destination / command.name / "SKILL.md", render_skill(command, allowed_fields)):
            report["written"] += 1
        else:
            report["unchanged"] += 1
    report["removed"] = remove_generated_leftovers(destination)
    return report


def render_skill(command, allowed_fields):
    kept = [line for key, lines in command.fields
            if allowed_fields is ALL_FIELDS or key in allowed_fields
            for line in lines]
    frontmatter = "\n".join(["---", f"name: {command.name}", *kept, "---"])
    return f"{frontmatter}\n\n{command.body.rstrip()}\n"


def write_if_changed(path, content):
    data = content.encode("utf-8")
    if path.is_file() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return True


def remove_generated_leftovers(destination):
    removed = [path for name in RETIRED_COMMANDS
               for path in [destination / name / "SKILL.md"] if remove_file(path)]
    removed += [path for lib_file in GENERATED_LIB_FILES
                for path in [destination / "lib" / lib_file] if remove_file(path)]
    return removed


def remove_file(path):
    if not path.is_file():
        return False
    path.unlink()
    remove_dir_if_empty(path.parent)
    return True


def remove_dir_if_empty(directory):
    if directory.is_dir() and not any(directory.iterdir()):
        directory.rmdir()


def legacy_files(home, targets, commands):
    names = [command.name for command in commands] + list(RETIRED_COMMANDS)
    candidates = []
    if "claude" in targets:
        candidates += [home / ".claude/commands" / f"{name}.md" for name in names]
        candidates += [home / ".claude/commands/lib" / lib_file for lib_file in GENERATED_LIB_FILES]
    if "agents" in targets:
        candidates += [home / ".gemini/commands" / f"{name}.toml" for name in names]
    if "copilot" in targets:
        candidates += [home / ".agent_obsidian/skills" / name / "SKILL.md" for name in names]
        candidates += [home / ".agent_obsidian/skills/lib" / lib_file for lib_file in GENERATED_LIB_FILES]
    return [path for path in candidates if path.is_file()]


def confirm_legacy(already_confirmed, ask):
    def confirm(files):
        if already_confirmed:
            return True
        print("\nCópias no formato antigo, que o sync não grava mais:")
        for path in files:
            print(f"  {path}")
        if not sys.stdin or not sys.stdin.isatty():
            print("Mantidas: sem terminal para confirmar. Rode com --remove-legacy para apagá-las.")
            return False
        return ask("Apagar esses arquivos? [s/N] ").strip().lower() in ("s", "sim", "y", "yes")
    return confirm


def remove_legacy(home, targets, commands, confirm):
    files = legacy_files(home, targets, commands)
    if not files or not confirm(files):
        return []
    for path in files:
        remove_file(path)
    remove_dir_if_empty(home / ".agent_obsidian/skills")
    print(f"Formato antigo: {len(files)} arquivos apagados.")
    return files


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
