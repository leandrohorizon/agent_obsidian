#!/usr/bin/env python3
"""Testes do gerador de Agent Skills (scripts/sync_skills.py).

Executar:
  python scripts/test_sync_skills.py

Rodam sobre pastas temporárias, via AGENT_OBSIDIAN_SYNC_HOME, sem tocar no que
está instalado.
"""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sync_skills  # noqa: E402

FORK_COMMAND = """---
description: Mostra o board num subagente barato. Use para ver os cards por estado.
model: haiku
context: fork
argument-hint: "[filtro]"
user-invocable: true
allowed-tools:
  - Read
  - Grep
---

Corpo do board-status.
"""

PLAIN_COMMAND = """---
description: Inicia um card. Use ao começar a trabalhar num card.
---

Corpo do start-card, com acentuação.
"""


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class SyncSkillsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.commands = self.root / "commands"
        self.home = self.root / "home"
        write(self.commands / "board-status.md", FORK_COMMAND)
        write(self.commands / "start-card.md", PLAIN_COMMAND)
        write(self.commands / "lib" / "common.sh", "echo lib\n")

    def tearDown(self):
        self.tmp.cleanup()

    def sync(self, *argv, answer="n"):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = sync_skills.main(list(argv), {"AGENT_OBSIDIAN_SYNC_HOME": str(self.home)},
                                    ask=lambda _prompt: answer, commands_dir=self.commands)
        return code, output.getvalue()

    def skill(self, folder, name):
        return (self.home / folder / name / "SKILL.md").read_text(encoding="utf-8")

    def snapshot(self):
        return {path: path.stat().st_mtime_ns for path in self.home.rglob("*") if path.is_file()}


class StructureTest(SyncSkillsTest):
    def test_every_target_gets_one_folder_per_command_with_name_equal_to_folder(self):
        code, _ = self.sync()
        self.assertEqual(code, 0)
        for folder in (".claude/skills", ".copilot/skills", ".agents/skills"):
            skills = sorted(path.name for path in (self.home / folder).iterdir())
            self.assertEqual(skills, ["board-status", "start-card"])
            for name in skills:
                self.assertTrue(self.skill(folder, name).startswith(f"---\nname: {name}\n"))

    def test_lib_is_not_copied(self):
        self.sync()
        self.assertFalse((self.home / ".claude/skills/lib").exists())

    def test_written_as_utf8_without_bom_and_body_preserved(self):
        self.sync("claude")
        data = (self.home / ".claude/skills/start-card/SKILL.md").read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
        self.assertTrue(data.decode("utf-8").endswith("---\n\nCorpo do start-card, com acentuação.\n"))

    def test_single_target_touches_only_its_folder(self):
        self.sync("copilot")
        self.assertTrue((self.home / ".copilot/skills").is_dir())
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.home / ".agents").exists())

    def test_gemini_is_an_alias_of_agents(self):
        self.sync("gemini")
        self.assertTrue((self.home / ".agents/skills/start-card/SKILL.md").is_file())

    def test_invalid_target_fails_without_writing(self):
        code, _ = self.sync("vscode")
        self.assertEqual(code, 2)
        self.assertFalse(self.home.exists())


class FieldFilterTest(SyncSkillsTest):
    def test_claude_keeps_every_field_including_multiline_lists(self):
        self.sync("claude")
        skill = self.skill(".claude/skills", "board-status")
        for line in ("model: haiku", "context: fork", "allowed-tools:", "  - Grep", 'argument-hint: "[filtro]"'):
            self.assertIn(line + "\n", skill)

    def test_copilot_keeps_only_its_fields(self):
        self.sync("copilot")
        skill = self.skill(".copilot/skills", "board-status")
        self.assertIn('argument-hint: "[filtro]"\n', skill)
        self.assertIn("user-invocable: true\n", skill)
        for dropped in ("model:", "context:", "allowed-tools:", "  - Read"):
            self.assertNotIn(dropped, skill)

    def test_agents_keeps_only_name_and_description(self):
        self.sync("agents")
        frontmatter = self.skill(".agents/skills", "board-status").split("---")[1]
        keys = [line.split(":")[0] for line in frontmatter.strip().splitlines()]
        self.assertEqual(keys, ["name", "description"])


class ValidationTest(SyncSkillsTest):
    def assert_refused(self, expected_message):
        code, output = self.sync()
        self.assertEqual(code, 1)
        self.assertIn(expected_message, output)
        self.assertFalse(self.home.exists(), "nada pode ser gravado quando a validação falha")

    def test_missing_description_is_refused(self):
        write(self.commands / "sem-descricao.md", "Corpo sem frontmatter.\n")
        self.assert_refused("sem-descricao: `description` ausente")

    def test_duplicated_description_is_refused(self):
        write(self.commands / "copia.md", PLAIN_COMMAND)
        self.assert_refused("start-card: `description` igual à de copia")

    def test_description_over_limit_is_refused(self):
        write(self.commands / "longa.md", f"---\ndescription: {'x' * 1025}\n---\n\ncorpo\n")
        self.assert_refused("longa: `description` com 1025 caracteres")

    def test_name_outside_spec_is_refused(self):
        write(self.commands / "Nome_Ruim.md", "---\ndescription: outra coisa\n---\n\ncorpo\n")
        self.assert_refused("Nome_Ruim: nome fora da spec")

    def test_name_in_frontmatter_is_refused(self):
        write(self.commands / "com-nome.md", "---\nname: outro\ndescription: outra coisa\n---\n\ncorpo\n")
        self.assert_refused("com-nome: `name` não fica no frontmatter")

    def test_large_body_only_warns(self):
        write(self.commands / "grande.md", "---\ndescription: comando grande\n---\n\n" + "palavra " * 3000)
        code, output = self.sync("claude")
        self.assertEqual(code, 0)
        self.assertIn("Aviso: grande: corpo com ~", output)


class IdempotencyTest(SyncSkillsTest):
    def test_second_run_writes_nothing(self):
        self.sync()
        before = self.snapshot()
        _, output = self.sync()
        self.assertEqual(self.snapshot(), before)
        self.assertIn("claude: 0 gravadas, 2 sem mudança", output)

    def test_changed_command_is_rewritten(self):
        self.sync("claude")
        write(self.commands / "start-card.md", PLAIN_COMMAND.replace("Corpo", "Novo corpo"))
        _, output = self.sync("claude")
        self.assertIn("claude: 1 gravadas, 1 sem mudança", output)
        self.assertIn("Novo corpo", self.skill(".claude/skills", "start-card"))


class CleanupTest(SyncSkillsTest):
    def test_retired_skills_and_generated_lib_are_removed(self):
        write(self.home / ".copilot/skills/resolve-card/SKILL.md", "velho")
        write(self.home / ".copilot/skills/lib/common.sh", "velho")
        self.sync("copilot")
        self.assertFalse((self.home / ".copilot/skills/resolve-card").exists())
        self.assertFalse((self.home / ".copilot/skills/lib").exists())

    def test_folders_the_sync_did_not_generate_are_kept(self):
        write(self.home / ".claude/skills/synced/SKILL.md", "de outra ferramenta")
        write(self.home / ".claude/skills/resolve-card/notas.md", "do usuário")
        self.sync("claude")
        self.assertTrue((self.home / ".claude/skills/synced/SKILL.md").is_file())
        self.assertTrue((self.home / ".claude/skills/resolve-card/notas.md").is_file())

    def seed_legacy(self):
        legacy = [
            self.home / ".claude/commands/start-card.md",
            self.home / ".claude/commands/lib/common.sh",
            self.home / ".gemini/commands/start-card.toml",
            self.home / ".agent_obsidian/skills/start-card/SKILL.md",
        ]
        for path in legacy:
            write(path, "antigo")
        write(self.home / ".claude/commands/meu-comando.md", "do usuário")
        write(self.home / ".gemini/commands/outro.toml", "do usuário")
        return legacy

    def test_legacy_copies_are_kept_without_confirmation(self):
        legacy = self.seed_legacy()
        self.sync(answer="n")
        self.assertTrue(all(path.is_file() for path in legacy))

    def test_legacy_copies_are_removed_after_confirmation_and_others_are_kept(self):
        legacy = self.seed_legacy()
        sync_skills.remove_legacy(self.home, list(sync_skills.TARGETS),
                                  sync_skills.load_commands(self.commands), lambda _files: True)
        self.assertFalse(any(path.exists() for path in legacy))
        self.assertFalse((self.home / ".agent_obsidian/skills").exists())
        self.assertTrue((self.home / ".claude/commands/meu-comando.md").is_file())
        self.assertTrue((self.home / ".gemini/commands/outro.toml").is_file())

    def test_remove_legacy_flag_confirms_without_prompt(self):
        legacy = self.seed_legacy()
        self.sync("--remove-legacy")
        self.assertFalse(any(path.exists() for path in legacy))


if __name__ == "__main__":
    unittest.main()
