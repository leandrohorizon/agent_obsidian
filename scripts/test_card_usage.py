#!/usr/bin/env python3
"""Testes de scripts/card-usage.py.

Executar:
  python scripts/test_card_usage.py
"""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("card-usage.py")
spec = importlib.util.spec_from_file_location("card_usage", MODULE_PATH)
usage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(usage)


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def usage_event(stamp, tokens_in, tokens_out=10, duration=60000):
    return json.dumps(
        {
            "type": "session.usage_record",
            "timestamp": stamp,
            "data": {
                "usage": {
                    "inputTokens": tokens_in,
                    "outputTokens": tokens_out,
                    "cacheReadTokens": 0,
                    "duration": duration,
                }
            },
        }
    )


def make_session(root, name, branch, repo, events, session_name="sess"):
    folder = root / name
    write(
        folder / "workspace.yaml",
        f"id: {name}\ncwd: C:\\repo\nrepository: {repo}\nbranch: {branch}\nname: {session_name}\n",
    )
    write(folder / "events.jsonl", "\n".join(events) + "\n")
    return folder


CARD = """---
repo: https://github.com/owner/repo.git
branch: feature/card-a
work_type: implementation
metricas_em:
---

### Descrição
teste
"""


class AttributionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "session-state"
        self.card = Path(self.tmp.name) / "card.md"
        write(self.card, CARD)

    def test_branch_beats_name_and_filters_repo(self):
        make_session(self.root, "s1", "feature/card-a", "git@github.com:owner/repo.git", [usage_event("2026-11-29T01:00:00.000Z", 100)])
        make_session(self.root, "s2", "feature/card-b", "git@github.com:owner/repo.git", [usage_event("2026-11-29T01:00:00.000Z", 999)])
        make_session(self.root, "s3", "feature/card-a", "git@github.com:other/repo.git", [usage_event("2026-11-29T01:00:00.000Z", 777)])

        report = usage.build_card_report(self.card, self.root)
        self.assertEqual(report["base"], "branch")
        self.assertEqual(report["delta"]["tokens_in"], 100)
        self.assertEqual([s["id"] for s in report["sessoes_atribuidas"]], ["s1"])

    def test_name_fallback_when_card_has_no_branch(self):
        card = Path(self.tmp.name) / "Ajuste do editor de regras.md"
        write(card, "---\nwork_type: report\n---\n\n### Descrição\nx\n")
        make_session(self.root, "s1", "", "", [usage_event("2026-11-29T01:00:00.000Z", 50)], session_name="/work-on-card Ajuste do editor de regras")
        make_session(self.root, "s2", "", "", [usage_event("2026-11-29T01:00:00.000Z", 90)], session_name="/work-on-card outro card")

        report = usage.build_card_report(card, self.root)
        self.assertEqual(report["base"], "nome")
        self.assertEqual(report["delta"]["tokens_in"], 50)

    def test_missing_branch_reports_reason(self):
        make_session(self.root, "s1", "feature/outra", "git@github.com:owner/repo.git", [usage_event("2026-11-29T01:00:00.000Z", 10)])
        report = usage.build_card_report(self.card, self.root)
        self.assertEqual(report["delta"]["tokens_in"], 0)
        self.assertIn("feature/card-a", report["motivo"])


class CheckpointTest(unittest.TestCase):
    """O filtro e por evento: uma sessao em andamento nao pode ser recontada."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "session-state"
        self.card = Path(self.tmp.name) / "card.md"
        write(self.card, CARD)
        make_session(
            self.root,
            "s1",
            "feature/card-a",
            "git@github.com:owner/repo.git",
            [usage_event("2026-11-29T01:00:00.000Z", 100), usage_event("2026-11-29T02:00:00.000Z", 200)],
        )

    def test_write_then_write_adds_nothing(self):
        self.assertTrue(usage.write_metrics(usage.build_card_report(self.card, self.root), self.card))
        self.assertEqual(usage.read_card(self.card)[1]["metricas_tokens_in"], "300")

        second = usage.build_card_report(self.card, self.root)
        self.assertEqual(second["delta"]["tokens_in"], 0)
        self.assertFalse(usage.write_metrics(second, self.card))
        self.assertEqual(usage.read_card(self.card)[1]["metricas_tokens_in"], "300")

    def test_same_session_across_writes_counts_once(self):
        usage.write_metrics(usage.build_card_report(self.card, self.root), self.card)
        events = self.root / "s1" / "events.jsonl"
        with events.open("a", encoding="utf-8") as handle:
            handle.write(usage_event("2026-11-29T03:00:00.000Z", 40) + "\n")
        usage.write_metrics(usage.build_card_report(self.card, self.root), self.card)

        report = usage.build_card_report(self.card, self.root)
        self.assertEqual(report["cumulativo"]["sessoes"], 1)
        self.assertEqual(usage.read_card(self.card)[1]["metricas_sessoes"], "1")

    def test_second_session_increments_the_count(self):
        usage.write_metrics(usage.build_card_report(self.card, self.root), self.card)
        make_session(self.root, "s2", "feature/card-a", "git@github.com:owner/repo.git", [usage_event("2026-11-30T01:00:00.000Z", 70)])
        usage.write_metrics(usage.build_card_report(self.card, self.root), self.card)

        fields = usage.read_card(self.card)[1]
        self.assertEqual(fields["metricas_sessoes"], "2")
        self.assertEqual(fields["metricas_tokens_in"], "370")

    def test_new_events_after_checkpoint_are_added_once(self):
        usage.write_metrics(usage.build_card_report(self.card, self.root), self.card)
        events = self.root / "s1" / "events.jsonl"
        with events.open("a", encoding="utf-8") as handle:
            handle.write(usage_event("2026-11-29T03:00:00.000Z", 40) + "\n")

        report = usage.build_card_report(self.card, self.root)
        self.assertEqual(report["delta"]["tokens_in"], 40)
        usage.write_metrics(report, self.card)
        self.assertEqual(usage.read_card(self.card)[1]["metricas_tokens_in"], "340")
        self.assertEqual(usage.build_card_report(self.card, self.root)["delta"]["tokens_in"], 0)


class FrontmatterTest(unittest.TestCase):
    def test_replaces_existing_and_appends_missing_without_touching_rest(self):
        text = "---\nrepo: x\nstatus:\n  - In Progress\n---\n\n### Corpo\n"
        updated = usage.set_frontmatter(text, {"metricas_sessoes": 2, "status": "In Review"})
        self.assertIn("metricas_sessoes: 2", updated)
        self.assertIn("status: In Review", updated)
        self.assertNotIn("  - In Progress", updated)
        self.assertIn("### Corpo", updated)

        again = usage.set_frontmatter(updated, {"metricas_sessoes": 3})
        self.assertEqual(again.count("metricas_sessoes"), 1)
        self.assertIn("metricas_sessoes: 3", again)

    def test_creates_frontmatter_when_absent(self):
        updated = usage.set_frontmatter("### Corpo\n", {"metricas_sessoes": 1})
        self.assertTrue(updated.startswith("---\nmetricas_sessoes: 1\n---\n"))

    def test_tolerates_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "card.md"
            path.write_bytes(b"\xef\xbb\xbf" + CARD.encode("utf-8"))
            fields = usage.read_card(path)[1]
        self.assertEqual(fields.get("branch"), "feature/card-a")


class RepoNormalizationTest(unittest.TestCase):
    def test_formats_converge(self):
        for url in (
            "git@github.com:owner/repo.git",
            "https://github.com/owner/repo.git",
            "https://github.com/owner/repo",
            "ssh://git@github.com/owner/repo",
        ):
            self.assertEqual(usage.normalize_repo(url), "owner/repo", url)


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
