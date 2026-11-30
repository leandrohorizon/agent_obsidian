#!/usr/bin/env python3
"""Testes de scripts/measure-context.py.

Executar:
  python scripts/test_measure_context.py

Cobrem o que o card "Carregamento seletivo de contexto no fluxo de cards" exige:
a matriz de carregamento falha quando cita arquivo ou grupo inexistente, a
leitura enxuta omite o que promete omitir e a sessao conta leituras repetidas.
"""

import contextlib
import importlib.util
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("measure-context.py")
spec = importlib.util.spec_from_file_location("measure_context", MODULE_PATH)
measure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measure)

CONDUCT = """# Conduct

<!-- context-matrix
always=conduct.md, IA best practices.md
card=card work types.md
code=code guidelines.md
commit=commit guidelines.md
-->
"""


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class VaultFixture:
    def __init__(self):
        self.conduct = CONDUCT
        self.files = {
            "IA best practices.md": "# IA\n" + "b" * 100,
            "card work types.md": "# Types\n" + "c" * 100,
            "code guidelines.md": "# Code\n" + "d" * 100,
            "commit guidelines.md": "# Commit\n" + "e" * 100,
        }

    def build(self, root):
        write(root / "guidelines" / "conduct.md", self.conduct)
        for name, content in self.files.items():
            write(root / "guidelines" / name, content)
        write(root / "condensed memory" / "operational" / "git.md", "x" * 50)
        write(root / "condensed memory" / "operational" / "docker.md", "y" * 50)
        return root


class BudgetMatrixTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name)
        VaultFixture().build(self.vault)

    def tearDown(self):
        self.tmp.cleanup()

    def test_profiles_resolve_from_matrix(self):
        rows = measure.build_guideline_rows(
            self.vault, measure.parse_matrix(self.vault / "guidelines" / "conduct.md")
        )
        by_name = {row["perfil"]: row for row in rows}
        self.assertEqual(
            by_name["contexto (card, sem codigo)"]["arquivos"],
            ["card work types.md", "conduct.md", "IA best practices.md"],
        )
        self.assertIn("commit guidelines.md", by_name["commit (implementation)"]["arquivos"])
        self.assertNotIn("commit guidelines.md", by_name["execucao (implementation)"]["arquivos"])

    def test_missing_file_in_matrix_fails(self):
        fixture = VaultFixture()
        fixture.conduct = fixture.conduct.replace(
            "code=code guidelines.md", "code=code guidelines.md, arquivo-fantasma.md"
        )
        write(self.vault / "guidelines" / "conduct.md", fixture.conduct)
        with self.assertRaises(measure.MatrixError) as context:
            measure.build_guideline_rows(
                self.vault, measure.parse_matrix(self.vault / "guidelines" / "conduct.md")
            )
        self.assertIn("arquivo-fantasma.md", str(context.exception))

    def test_missing_group_in_matrix_fails(self):
        fixture = VaultFixture()
        fixture.conduct = fixture.conduct.replace("commit=commit guidelines.md", "")
        write(self.vault / "guidelines" / "conduct.md", fixture.conduct)
        with self.assertRaises(measure.MatrixError) as context:
            measure.build_guideline_rows(
                self.vault, measure.parse_matrix(self.vault / "guidelines" / "conduct.md")
            )
        self.assertIn("commit", str(context.exception))

    def test_budget_reports_failure_instead_of_raising(self):
        fixture = VaultFixture()
        fixture.conduct = fixture.conduct.replace("card=card work types.md", "card=sumiu.md")
        write(self.vault / "guidelines" / "conduct.md", fixture.conduct)
        with contextlib.redirect_stderr(io.StringIO()):
            result = measure.build_budget(self.vault, None, False, "", "", "execucao")
        self.assertIsNone(result)


class SessionLoadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name)
        VaultFixture().build(self.vault)
        write(self.vault / "condensed memory" / "agreements" / "commit-language.md", "z" * 3072)
        write(self.vault / "condensed memory" / "agreements" / "response-language.md", "w" * 70)

    def tearDown(self):
        self.tmp.cleanup()

    def budget(self, operational, agreements):
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            result = measure.build_budget(self.vault, None, False, operational, agreements, "execucao")
        return result["carga"], errors.getvalue()

    def test_agreements_count_only_selected_themes_after(self):
        without, _ = self.budget("git", "")
        with_theme, _ = self.budget("git", "commit-language")
        self.assertEqual(with_theme["temas_de_acordo"], ["commit-language.md"])
        self.assertEqual(without["temas_de_acordo"], [])
        self.assertAlmostEqual(with_theme["depois_kb"] - without["depois_kb"], 3.0, places=1)
        self.assertEqual(with_theme["antes_kb"], without["antes_kb"])

    def test_agreements_alone_builds_session_load(self):
        carga, _ = self.budget("", "response-language")
        self.assertEqual(carga["temas_de_acordo"], ["response-language.md"])
        self.assertEqual(carga["areas_operacionais"], [])

    def test_unknown_theme_is_reported_and_ignored(self):
        carga, errors = self.budget("", "inexistente")
        self.assertEqual(carga["temas_de_acordo"], [])
        self.assertIn("temas de acordo inexistentes: inexistente", errors)


REAL_CONDUCT = Path(__file__).resolve().parent.parent / "guidelines" / "conduct.md"
ALWAYS_HEADING = "**Sempre carregado:**"
ON_DEMAND_HEADING = "**Sob demanda, no ponto nomeado:**"
DOCUMENTED_NAME = re.compile(r"^[-|]\s*`([^`]+)`")


def documented_files(conduct_text, heading):
    """Arquivos citados na lista ou tabela que vem logo depois do heading."""
    names = []
    for line in conduct_text.split(heading, 1)[1].splitlines():
        stripped = line.strip()
        if stripped.startswith(("-", "|")):
            match = DOCUMENTED_NAME.match(stripped)
            if match:
                names.append(match.group(1))
        elif stripped and names:
            break
    return sorted(names)


def matrix_files(matrix, groups):
    return sorted(name for group in groups for name in matrix[group])


class ConductMatrixSyncTest(unittest.TestCase):
    ON_DEMAND_GROUPS = ("card", "code", "commit")

    def assert_in_sync(self, conduct_path):
        text = conduct_path.read_text(encoding="utf-8")
        matrix = measure.parse_matrix(conduct_path)
        self.assertEqual(documented_files(text, ALWAYS_HEADING), matrix_files(matrix, ("always",)))
        self.assertEqual(
            documented_files(text, ON_DEMAND_HEADING),
            matrix_files(matrix, self.ON_DEMAND_GROUPS),
        )

    def test_real_conduct_table_matches_matrix(self):
        self.assert_in_sync(REAL_CONDUCT)

    def test_divergence_is_detected(self):
        text = REAL_CONDUCT.read_text(encoding="utf-8").replace(
            "| `commit guidelines.md` |", "| `outra guideline.md` |"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "conduct.md"
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(AssertionError):
                self.assert_in_sync(path)


class CardAnalysisTest(unittest.TestCase):
    def test_omits_discussions_and_done_tasks(self):
        card = """---
work_type: implementation
---

### Descrição
curta

### Tarefas
- [x] feita e longa o suficiente para pesar no total
- [ ] pendente

### Discussões
texto longo que nao deve entrar na leitura enxuta

### Descrição Técnica do que Foi Feito
detalhe
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "card.md"
            path.write_text(card, encoding="utf-8")
            analysis = measure.analyze_card(path)

        sections = {row["secao"].strip(): row for row in analysis["secoes"]}
        self.assertEqual(sections["### Discussões"]["bytes_lido"], 0)
        self.assertLess(sections["### Tarefas"]["bytes_lido"], sections["### Tarefas"]["bytes"])
        self.assertGreater(sections["### Descrição Técnica do que Foi Feito"]["bytes_lido"], 0)
        self.assertGreater(analysis["reducao_percentual"], 0)

    def test_ignores_headings_inside_fence(self):
        card = """### Descrição
texto

```markdown
### Discussões
isto e exemplo, nao secao
```
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "card.md"
            path.write_text(card, encoding="utf-8")
            analysis = measure.analyze_card(path)

        names = [row["secao"].strip() for row in analysis["secoes"]]
        self.assertEqual(names, ["frontmatter", "### Descrição"])


class LeanViewTest(unittest.TestCase):
    CARD = """---
work_type: implementation
depends_on:
  - "[[outro]]"
---

### Descrição
objetivo curto

### Tarefas
- [x] tarefa concluida longa o suficiente para provar que sai
- [ ] tarefa pendente

### Discussões
#### 2026-11-20 10:00
historico que nao deve aparecer

### Descrição Técnica do que Foi Feito
decisao tecnica

### Conhecimento Adquirido pela IA
aprendizado
"""

    def build(self):
        self.tmp = tempfile.TemporaryDirectory()
        path = Path(self.tmp.name) / "card.md"
        path.write_text(self.CARD, encoding="utf-8")
        self.addCleanup(self.tmp.cleanup)
        return path

    def test_omits_discussions_and_done_tasks(self):
        body, kept, total = measure.build_lean_view(self.build())
        self.assertNotIn("historico que nao deve aparecer", body)
        self.assertNotIn("tarefa concluida", body)
        self.assertIn("tarefa pendente", body)
        self.assertIn("decisao tecnica", body)
        self.assertIn("aprendizado", body)
        self.assertIn("[[outro]]", body)
        self.assertIn("omitido", body)
        self.assertLess(kept, total)

    def test_keeps_section_headings(self):
        body, _, _ = measure.build_lean_view(self.build())
        self.assertIn("### Descrição\n", body)
        self.assertIn("### Tarefas\n", body)
        self.assertIn("### Descrição Técnica do que Foi Feito\n", body)
        self.assertNotIn("#### 2026-11-20", body)

    def test_section_returns_raw_text_for_editing(self):
        body, kept, _ = measure.build_lean_view(self.build(), "tarefas")
        self.assertIn("tarefa concluida", body)
        self.assertIn("tarefa pendente", body)
        self.assertEqual(kept, len(body.encode("utf-8")))

    def test_unknown_section_returns_none(self):
        body, _, _ = measure.build_lean_view(self.build(), "inexistente")
        self.assertIsNone(body)


class SessionMetricsTest(unittest.TestCase):
    def test_counts_repeated_reads_and_media(self):
        def view(path, chars, message):
            return {
                "toolId": "view",
                "invocationMessage": {"value": message},
                "resultDetails": {
                    "input": json.dumps({"path": path}),
                    "output": [{"value": "x" * chars}],
                },
            }

        chat = {
            "requests": [
                {
                    "promptTokens": 1000,
                    "response": [
                        view(r"C:\repo\Main.kt", 500, "Read Main.kt"),
                        view(r"C:\repo\Main.kt", 500, "Read Main.kt"),
                        view(r"C:\repo\shot.png", 400, "Read shot.png"),
                        {"toolId": "powershell", "invocationMessage": {"value": "Run test"}},
                    ],
                },
                {"promptTokens": 2000, "response": []},
            ]
        }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chat.json"
            path.write_text(json.dumps(chat), encoding="utf-8")
            result = measure.build_session(path)

        self.assertEqual(result["requisicoes"], 2)
        self.assertEqual(result["chamadas_ferramenta"], 4)
        self.assertEqual(result["prompt_tokens_total"], 3000)
        self.assertEqual(result["prompt_tokens_maximo"], 2000)
        self.assertEqual(result["leituras_de_midia"], 1)
        self.assertEqual(result["caracteres_de_midia"], 400)
        self.assertEqual(result["leituras_repetidas"][0]["leituras"], 2)
        self.assertEqual(result["invocacoes_repetidas"][0]["vezes"], 2)


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
