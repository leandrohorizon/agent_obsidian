#!/usr/bin/env python3
"""Leva as regras do vault para as instrucoes gerais das ferramentas de IA.

O `AGENTS.md` do vault so e lido em sessao aberta no vault. Este script grava um
trecho curto, entre marcadores, no arquivo que cada ferramenta le em qualquer
pasta. O resto do arquivo nao muda, e gravar de novo atualiza o trecho.

Uso:
  python scripts/global_instructions.py --show      mostra o trecho e os arquivos
  python scripts/global_instructions.py --install   grava ou atualiza
  python scripts/global_instructions.py --remove    tira o trecho

So entram as ferramentas ja usadas na maquina. Base = $AGENT_OBSIDIAN_SYNC_HOME
ou $HOME; a pasta do Codex segue $CODEX_HOME.
"""

import argparse
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from detect_project import configure_output, main_clone_of

START_MARKER = "<!-- agent-obsidian:start -->"
END_MARKER = "<!-- agent-obsidian:end -->"
FOLDERS_CREATED_BY_SYNC = {"skills"}
BLOCK_TEMPLATE = """{start}
# Agent Obsidian

O vault `{vault}` guarda os cards e a memória dos projetos desta máquina.

- **Antes de responder sobre um projeto, app ou funcionalidade**, busque o nome em
  `{vault}/condensed memory/` e leia só os arquivos que casam. O nome pode ser
  diferente do nome do repositório. Não diga que não conhece um nome sem buscar.
- **Pedido de alteração fora de um card vira card** (comando `create-card`) antes de
  editar qualquer arquivo. Se já existe card para o assunto, use-o. Em algo simples
  (um typo, uma linha), pergunte se o usuário quer card ou a mudança direto.
  Pergunta e consulta não precisam de card.
- **Mantenha o card sempre atualizado**, na mesma resposta em que algo muda e sem o
  usuário pedir, também em conversa livre, fora das skills. Atualize todas as seções
  que a mudança toca (descrição, tarefas, discussões, o que foi feito, aprendizado) e
  corrija o que deixou de ser verdade.
- **Toda etapa de um card é feita pela skill dela, obrigatoriamente**, mesmo que o
  pedido não cite a skill: criar → `create-card`; refinar → `refine-card`; iniciar →
  `start-card`; trabalhar ou continuar → `work-on-card`; abrir PR → `review-card`;
  revisar PR → `review-pr`; concluir depois do merge → `complete-card`.
  - Pedido com várias etapas: uma skill por etapa, na ordem.
  - Carregue a skill de novo a cada card, mesmo em sessão longa ou com o histórico
    resumido. Não refaça os passos dela à mão.
  - Se ela não carregar, avise e siga `{vault}/commands/{{nome}}.md`.
  - Ao fim da etapa, diga qual skill usou.
{end}"""


@dataclass(frozen=True)
class Tool:
    folder: str
    file: str
    folder_variable: str = ""


TOOLS = {
    "Claude Code": Tool(".claude", "CLAUDE.md"),
    "Copilot": Tool(".copilot", "copilot-instructions.md"),
    "Gemini CLI": Tool(".gemini", "GEMINI.md"),
    "Codex": Tool(".codex", "AGENTS.md", "CODEX_HOME"),
}


class InstructionsError(Exception):
    pass


def main(argv=None, variables=os.environ, vault=None):
    configure_output()
    options = parse_arguments(argv)
    home = Path(variables.get("AGENT_OBSIDIAN_SYNC_HOME") or Path.home())
    files = instruction_files(home, variables)
    block = build_block(vault or main_clone_of(Path(__file__).resolve().parent.parent))
    if not files:
        print("Nenhuma ferramenta de IA encontrada nesta máquina.")
    if options.show:
        print(block + "\n")
    failures = [tool for tool, path in files.items() if not apply(options, tool, path, block)]
    return 1 if failures else 0


def parse_arguments(argv):
    parser = argparse.ArgumentParser(description="Regras do vault nas instruções gerais das ferramentas de IA.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--show", action="store_true", help="mostra o trecho e os arquivos, sem gravar")
    mode.add_argument("--install", action="store_true", help="grava ou atualiza o trecho")
    mode.add_argument("--remove", action="store_true", help="tira o trecho")
    return parser.parse_args(argv)


def apply(options, tool, path, block):
    try:
        if options.show:
            outcome = "atualizado" if is_current(path, block) else "sem o trecho atual"
        elif options.install:
            outcome = "gravado" if write_block(path, block) else "já estava atualizado"
        else:
            outcome = "removido" if remove_block(path) else "não tinha o trecho"
    except (InstructionsError, OSError) as error:
        print(f"❌ {tool}: {path} não foi alterado ({error})", file=sys.stderr)
        return False
    print(f"{tool}: {outcome} — {path}")
    warn_if_hidden(path)
    return True


def warn_if_hidden(path):
    override = path.with_name("AGENTS.override.md")
    if path.name == "AGENTS.md" and override.exists() and override.stat().st_size:
        print(f"⚠️ {override} existe e faz o Codex ignorar {path.name}", file=sys.stderr)


def instruction_files(home, variables):
    folders = {name: tool_folder(tool, home, variables) for name, tool in TOOLS.items()}
    return {name: folder / TOOLS[name].file for name, folder in folders.items() if is_used(folder)}


def tool_folder(tool, home, variables):
    custom = variables.get(tool.folder_variable) if tool.folder_variable else None
    return Path(custom) if custom else Path(home) / tool.folder


def is_used(folder):
    return folder.is_dir() and any(child.name not in FOLDERS_CREATED_BY_SYNC for child in folder.iterdir())


def build_block(vault):
    return BLOCK_TEMPLATE.format(start=START_MARKER, end=END_MARKER, vault=Path(vault).as_posix())


def is_current(path, block):
    before, current, after = split_content(read_text(path))
    return current == block


def write_block(path, block):
    original = read_text(path)
    before, current, after = split_content(original)
    if current == block:
        return False
    if current is None and before:
        before = before.rstrip("\n") + "\n\n"
    save(path, original, before + block + (after or "\n"))
    return True


def remove_block(path):
    original = read_text(path)
    before, current, after = split_content(original)
    if current is None:
        return False
    remaining = "\n\n".join(part for part in (before.rstrip("\n"), after.strip("\n")) if part)
    if remaining:
        save(path, original, remaining + "\n")
    else:
        path.unlink()
    return True


def split_content(text):
    content = text.replace("\r\n", "\n")
    starts, ends = content.count(START_MARKER), content.count(END_MARKER)
    if starts == ends == 0:
        return content, None, ""
    start, end = content.find(START_MARKER), content.find(END_MARKER)
    if starts != 1 or ends != 1 or end < start:
        raise InstructionsError("marcadores agent-obsidian incompletos ou repetidos; corrija à mão")
    end += len(END_MARKER)
    return content[:start], content[start:end], content[end:]


def read_text(path):
    if not path.exists():
        return ""
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as error:
        raise InstructionsError("o arquivo não está em UTF-8") from error


def save(path, original, content):
    target = path.resolve()
    encoded = (content.replace("\n", "\r\n") if "\r\n" in original else content).encode("utf-8")
    descriptor, temporary = tempfile.mkstemp(dir=target.parent, prefix=".agent-obsidian-")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
        if target.exists():
            os.chmod(temporary, target.stat().st_mode)
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    sys.exit(main())
