#!/usr/bin/env python3
"""Testes das instrucoes gerais (scripts/global_instructions.py).

Executar:
  python scripts/test_global_instructions.py

Rodam em HOME temporario, sem tocar nos arquivos reais das ferramentas.
"""

import contextlib
import io
import re
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import global_instructions as instructions  # noqa: E402

VAULT = Path(__file__).resolve().parent.parent
FLOW_SKILLS = {"create-card", "refine-card", "start-card", "work-on-card", "review-card", "review-pr", "complete-card"}
USER_CONTENT = "# Minhas regras\n\nSempre em português.\n"


class GlobalInstructionsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.file = self.home / ".gemini" / "GEMINI.md"
        self.file.parent.mkdir()
        (self.file.parent / "settings.json").write_text("{}", encoding="utf-8")

    def run_script(self, mode, vault="C:/vault", **variables):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output), \
                unittest.mock.patch.object(instructions, "configure_output"):
            code = instructions.main([mode], {"AGENT_OBSIDIAN_SYNC_HOME": str(self.home), **variables}, vault)
        return code, output.getvalue()

    def test_creates_missing_file_and_removes_it_again(self):
        self.assertEqual(0, self.run_script("--install")[0])
        self.assertIn("C:/vault/condensed memory/", self.file.read_text(encoding="utf-8"))
        self.run_script("--remove")
        self.assertFalse(self.file.exists())

    def test_preserves_user_content_through_install_and_remove(self):
        for content in (USER_CONTENT, USER_CONTENT.replace("\n", "\r\n")):
            with self.subTest(content=content):
                self.file.write_bytes(content.encode("utf-8"))
                self.run_script("--install")
                self.assertTrue(self.file.read_bytes().startswith(content.encode("utf-8")))
                self.run_script("--remove")
                self.assertEqual(content.encode("utf-8"), self.file.read_bytes())

    def test_second_run_changes_nothing(self):
        self.file.write_text(USER_CONTENT, encoding="utf-8")
        self.run_script("--install")
        first = self.file.read_bytes()
        self.assertIn("já estava atualizado", self.run_script("--install")[1])
        self.assertEqual(first, self.file.read_bytes())

    def test_updates_block_in_place_when_vault_moves(self):
        self.run_script("--install")
        with self.file.open("a", encoding="utf-8") as stream:
            stream.write("\ndepois do trecho\n")
        self.run_script("--install", vault="D:/outro")
        text = self.file.read_text(encoding="utf-8")
        self.assertIn("D:/outro", text)
        self.assertNotIn("C:/vault", text)
        self.assertEqual(1, text.count(instructions.START_MARKER))
        self.assertTrue(text.endswith("\ndepois do trecho\n"))

    def test_broken_markers_or_encoding_leave_file_untouched(self):
        for content in (f"a\n{instructions.START_MARKER}\nb\n".encode(), "ação".encode("latin-1")):
            with self.subTest(content=content):
                self.file.write_bytes(content)
                self.assertEqual(1, self.run_script("--install")[0])
                self.assertEqual(1, self.run_script("--remove")[0])
                self.assertEqual(content, self.file.read_bytes())

    def test_failed_replace_keeps_original_and_next_run_recovers(self):
        self.file.write_text(USER_CONTENT, encoding="utf-8")
        before = self.file.read_bytes()
        with unittest.mock.patch.object(instructions.os, "replace", side_effect=OSError("disco cheio")):
            self.assertEqual(1, self.run_script("--install")[0])
        self.assertEqual(before, self.file.read_bytes())
        self.assertEqual({"GEMINI.md", "settings.json"}, {path.name for path in self.file.parent.iterdir()})
        self.assertEqual(0, self.run_script("--install")[0])

    def test_show_writes_nothing(self):
        self.assertIn("create-card", self.run_script("--show")[1])
        self.assertFalse(self.file.exists())

    def test_ignores_absent_tool_and_folder_created_only_by_sync(self):
        (self.home / ".claude" / "skills").mkdir(parents=True)
        self.run_script("--install")
        self.assertFalse((self.home / ".claude" / "CLAUDE.md").exists())
        self.assertFalse((self.home / ".copilot").exists())

    def test_codex_uses_custom_folder_and_warns_about_override(self):
        codex = self.home / "codex"
        codex.mkdir()
        (codex / "AGENTS.override.md").write_text("outra regra", encoding="utf-8")
        output = self.run_script("--install", CODEX_HOME=str(codex))[1]
        self.assertTrue((codex / "AGENTS.md").exists())
        self.assertIn("AGENTS.override.md", output)


class FlowSkillsRuleTest(unittest.TestCase):
    def test_every_copy_of_the_rule_names_all_flow_skills_and_only_existing_ones(self):
        existing = {path.stem for path in (VAULT / "commands").glob("*.md")}
        copies = {
            "global": instructions.build_block(VAULT),
            "AGENTS.md": section("AGENTS.md", "## Every card stage runs its skill"),
            "conduct.md": section("guidelines/conduct.md", "## Skills do fluxo"),
        }
        for name, text in copies.items():
            with self.subTest(copy=name):
                cited = set(re.findall(r"`/?([a-z]+(?:-[a-z]+)+)`", text))
                self.assertEqual(set(), FLOW_SKILLS - cited)
                self.assertEqual(set(), cited - existing)

    def test_fallback_points_to_the_command_file_in_the_vault(self):
        self.assertIn("C:/vault/commands/{nome}.md", instructions.build_block("C:/vault"))


class CardUpToDateRuleTest(unittest.TestCase):
    def test_every_copy_tells_to_update_the_whole_card_in_the_same_reply(self):
        copies = {
            "global": (" ".join(instructions.build_block(VAULT).split()), "na mesma resposta", "todas as seções"),
            "AGENTS.md": (unwrapped("AGENTS.md", "## Always keep the card up to date"), "in the same reply", "every section"),
            "conduct.md": (unwrapped("guidelines/conduct.md", "## Card sempre atualizado"), "na mesma resposta", "Todas as seções"),
        }
        for name, (text, *requirements) in copies.items():
            for requirement in requirements:
                with self.subTest(copy=name, requirement=requirement):
                    self.assertIn(requirement, text)


def unwrapped(file, heading):
    return " ".join(section(file, heading).split())


def section(file, heading):
    text = (VAULT / file).read_text(encoding="utf-8")
    found = re.search(rf"^{re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return found.group(1) if found else ""


if __name__ == "__main__":
    unittest.main()
