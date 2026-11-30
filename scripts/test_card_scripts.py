#!/usr/bin/env python3
"""Testes dos scripts deterministicos do fluxo de cards.

Executar:
  python scripts/test_card_scripts.py

Cobrem get_vault_path.py, detect_project.py, resolve_card.py e
init_agent_state.py — os comandos que viraram scripts no card "Selecao de
modelo por etapa e por card" —, incluindo os caminhos de erro.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import detect_project  # noqa: E402
import get_vault_path  # noqa: E402
import init_agent_state  # noqa: E402
import resolve_card  # noqa: E402


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()


class GetVaultPathTest(TempDirTest):
    def test_state_file_wins_over_environment(self):
        write(self.root / ".agent_obsidian", json.dumps({"vault_path": "/vault/estado"}))
        result = get_vault_path.resolve_vault_path(self.root, {"OBSIDIAN_VAULT_PATH": "/vault/env"})
        self.assertEqual(result, "/vault/estado")

    def test_environment_is_the_fallback(self):
        result = get_vault_path.resolve_vault_path(self.root, {"OBSIDIAN_VAULT_PATH": "/vault/env"})
        self.assertEqual(result, "/vault/env")

    def test_invalid_state_falls_back_to_environment(self):
        write(self.root / ".agent_obsidian", "{ nao e json")
        result = get_vault_path.resolve_vault_path(self.root, {"OBSIDIAN_VAULT_PATH": "/vault/env"})
        self.assertEqual(result, "/vault/env")

    def test_empty_vault_path_in_state_falls_back(self):
        write(self.root / ".agent_obsidian", json.dumps({"vault_path": "  "}))
        result = get_vault_path.resolve_vault_path(self.root, {"OBSIDIAN_VAULT_PATH": "/vault/env"})
        self.assertEqual(result, "/vault/env")

    def test_no_source_returns_none(self):
        self.assertIsNone(get_vault_path.resolve_vault_path(self.root, {}))


class DetectProjectTest(TempDirTest):
    def test_normalizes_case_hyphen_and_space(self):
        self.assertEqual(detect_project.normalize_project_name("My-Awesome Project"), "my_awesome_project")

    def test_uses_directory_basename(self):
        project = self.root / "Notification-Listener"
        project.mkdir()
        self.assertEqual(detect_project.detect_project(project), "notification_listener")


class ResolveCardTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.board = self.root / "board"
        write(self.board / "1.not_started" / "proj" / "Meu Card.md", "a")
        write(self.board / "4.done" / "proj" / "Meu Card.md", "b")
        write(self.board / "0.backlog" / "Outro.md", "c")

    def resolve(self, argument, states=resolve_card.SEARCH_ORDER):
        return resolve_card.resolve_card(self.root, argument, states)

    def test_name_search_is_recursive_and_ignores_case(self):
        path, warning = self.resolve("meu card")
        self.assertEqual(path, self.board / "1.not_started" / "proj" / "Meu Card.md")
        self.assertIsNone(warning)

    def test_search_order_picks_first_state(self):
        path, _ = self.resolve("Meu Card.md", ("4.done", "1.not_started"))
        self.assertEqual(path, self.board / "4.done" / "proj" / "Meu Card.md")

    def test_name_is_exact_not_substring(self):
        with self.assertRaises(resolve_card.CardError) as context:
            self.resolve("Meu")
        self.assertIn('Card "Meu" não encontrado', str(context.exception))
        self.assertIn("- proj/Meu Card.md", str(context.exception))

    def test_absolute_path_is_read_without_search(self):
        card = self.board / "4.done" / "proj" / "Meu Card.md"
        path, warning = self.resolve(str(card))
        self.assertEqual(path, card)
        self.assertIsNone(warning)

    def test_stale_path_falls_back_to_name_with_warning(self):
        stale = self.board / "2.in_progress" / "proj" / "Outro.md"
        path, warning = self.resolve(str(stale))
        self.assertEqual(path, self.board / "0.backlog" / "Outro.md")
        self.assertIn("desatualizado", warning)

    def test_path_outside_board_is_rejected(self):
        outside = self.root / "docs" / "Meu Card.md"
        write(outside, "x")
        with self.assertRaises(resolve_card.CardError) as context:
            self.resolve(str(outside))
        self.assertIn("fora de", str(context.exception))

    def test_is_card_path_matches_conduct_rule(self):
        self.assertTrue(resolve_card.is_card_path("C:/vault/board/2.in_progress/p/card.md"))
        self.assertTrue(resolve_card.is_card_path("board\\1.not_started\\card.MD"))
        self.assertFalse(resolve_card.is_card_path("card.md"))
        self.assertFalse(resolve_card.is_card_path("projeto/card"))

    def test_state_of_returns_folder_under_board(self):
        card = self.board / "1.not_started" / "proj" / "Meu Card.md"
        self.assertEqual(resolve_card.state_of(self.board, card), "1.not_started")


class InitAgentStateTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.project = self.root / "My-Project"
        self.project.mkdir()
        self.vault = str(self.root / "vault")
        self.state_path = self.project / ".agent_obsidian"

    def state(self):
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def test_creates_default_state(self):
        changes = init_agent_state.ensure_agent_state(self.project, self.vault)
        state = self.state()
        self.assertEqual(changes, [".agent_obsidian criado"])
        self.assertEqual(state["version"], "2.0")
        self.assertIsNone(state["current_card"])
        self.assertTrue(state["condensed_memory_path"].endswith(os.path.join("projects", "my_project.md")))

    def test_recreates_invalid_json(self):
        write(self.state_path, "{ quebrado")
        init_agent_state.ensure_agent_state(self.project, self.vault)
        self.assertEqual(self.state()["vault_path"], self.vault)

    def test_valid_state_is_left_untouched(self):
        init_agent_state.ensure_agent_state(self.project, self.vault)
        before = self.state_path.read_bytes()
        self.assertEqual(init_agent_state.ensure_agent_state(self.project, self.vault), [])
        self.assertEqual(self.state_path.read_bytes(), before)

    def test_migrates_old_version_and_keeps_current_card(self):
        card = {"name": "card", "path": "/x/card.md"}
        write(self.state_path, json.dumps({
            "version": "1.0",
            "vault_path": self.vault,
            "guidelines_path": "/antigo/guidelines",
            "condensed_memory_path": "/antigo/memoria.md",
            "code_guidelines_path": "/antigo/code.md",
            "conduct_path": "/antigo/conduct.md",
            "current_card": card,
        }))
        changes = init_agent_state.ensure_agent_state(self.project, self.vault)
        state = self.state()
        self.assertEqual(len(changes), 3)
        self.assertEqual(state["version"], "2.0")
        self.assertEqual(state["current_card"], card)
        self.assertEqual(state["guidelines_path"], str(Path(self.vault) / "guidelines"))
        self.assertNotIn("code_guidelines_path", state)
        self.assertNotIn("conduct_path", state)
        self.assertIn("my_project.md", state["condensed_memory_path"])

    def test_guidelines_path_with_other_separator_is_not_rewritten(self):
        init_agent_state.ensure_agent_state(self.project, self.vault)
        state = self.state()
        state["guidelines_path"] = state["guidelines_path"].replace("\\", "/")
        write(self.state_path, json.dumps(state))
        self.assertEqual(init_agent_state.ensure_agent_state(self.project, self.vault), [])


if __name__ == "__main__":
    unittest.main()
