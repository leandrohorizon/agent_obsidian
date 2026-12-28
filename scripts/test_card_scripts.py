#!/usr/bin/env python3
"""Testes dos scripts deterministicos do fluxo de cards.

Executar:
  python scripts/test_card_scripts.py

Cobrem get_vault_path.py, detect_project.py, resolve_card.py,
init_agent_state.py, index_projects.py e resolve_card_project.py, incluindo os
caminhos de erro.
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import detect_project  # noqa: E402
import get_vault_path  # noqa: E402
import index_projects  # noqa: E402
import init_agent_state  # noqa: E402
import resolve_card  # noqa: E402
import resolve_card_project  # noqa: E402

COMMANDS_LIB = Path(__file__).resolve().parent.parent / "commands" / "lib"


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
        project = self.root / "Meu-Projeto"
        project.mkdir()
        self.assertEqual(detect_project.detect_project(project), "meu_projeto")


class DetectProjectWorktreeTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.main = git_clone(self.root / "Clone-Principal")
        git = ["git", "-C", str(self.main), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "base"], check=True)
        self.worktree = self.root / "pasta-da-worktree"
        subprocess.run([*git, "worktree", "add", "-q", "-b", "feature/card", str(self.worktree)], check=True)

    def test_worktree_uses_the_main_clone_name(self):
        self.assertEqual(detect_project.detect_project(self.worktree), "clone_principal")
        self.assertEqual(detect_project.detect_project(self.main), "clone_principal")

    def test_init_agent_state_in_worktree_points_to_main_clone_memory(self):
        vault = str(self.root / "vault")
        init_agent_state.ensure_agent_state(self.worktree, vault)
        state = json.loads((self.worktree / ".agent_obsidian").read_text(encoding="utf-8"))
        self.assertTrue(state["condensed_memory_path"].endswith(os.path.join("projects", "clone_principal.md")))

    def test_dot_git_file_that_git_cannot_read_falls_back_to_folder_name(self):
        broken = self.root / "Pasta-Quebrada"
        write(broken / ".git", "gitdir: /nao/existe\n")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(detect_project.detect_project(broken), "pasta_quebrada")
        self.assertIn("é uma git worktree", stderr.getvalue())
        self.assertIn("usando o nome da própria pasta", stderr.getvalue())

    def test_folder_without_git_uses_its_own_name_without_warning(self):
        plain = self.root / "Sem-Git"
        plain.mkdir()
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(detect_project.detect_project(plain), "sem_git")
        self.assertEqual(stderr.getvalue(), "")

    def test_index_skips_worktree_by_the_same_check(self):
        self.assertIs(index_projects.is_worktree, detect_project.is_worktree)
        self.assertTrue(detect_project.is_worktree(self.worktree))
        self.assertFalse(detect_project.is_worktree(self.main))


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


class CardTemplatesTest(unittest.TestCase):
    def test_origin_vem_logo_depois_de_owner_nos_5_templates(self):
        pasta = Path(__file__).resolve().parent.parent / "templates" / "card"
        templates = sorted(pasta.glob("*.md"))
        self.assertEqual(len(templates), 5)
        for template in templates:
            chaves = []
            for linha in template.read_text(encoding="utf-8").splitlines()[1:]:
                if linha.strip() == "---":
                    break
                if linha and linha[0] not in " -":
                    chaves.append(linha.split(":", 1)[0])
            self.assertIn("owner", chaves, template.name)
            self.assertEqual(
                chaves[chaves.index("owner") + 1], "origin", template.name
            )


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

    def test_newer_version_is_blocked_and_left_untouched(self):
        for version in ("2.0.1", "2.1", 2.5, "2.10", "3.0"):
            with self.subTest(version=version):
                write(self.state_path, json.dumps({"version": version, "campo_novo": "x"}))
                before = self.state_path.read_bytes()
                with self.assertRaises(init_agent_state.NewerStateVersionError):
                    init_agent_state.ensure_agent_state(self.project, self.vault)
                self.assertEqual(self.state_path.read_bytes(), before)

    def test_older_or_unreadable_version_is_migrated(self):
        for version in ("1.0", "1.9", "2", "2.0.0", "", "abc", None):
            with self.subTest(version=version):
                write(self.state_path, json.dumps({"version": version}))
                init_agent_state.ensure_agent_state(self.project, self.vault)
                self.assertEqual(self.state()["version"], "2.0")

    def test_command_line_fails_with_message_on_newer_version(self):
        write(self.state_path, json.dumps({"version": "2.5"}))
        result = subprocess.run(
            [sys.executable, init_agent_state.__file__, "--dir", str(self.project)],
            capture_output=True,
            encoding="utf-8",
            env={**os.environ, "OBSIDIAN_VAULT_PATH": self.vault},
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("2.5", result.stderr)
        self.assertIn("mais nova", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_guidelines_path_with_other_separator_is_not_rewritten(self):
        init_agent_state.ensure_agent_state(self.project, self.vault)
        state = self.state()
        state["guidelines_path"] = state["guidelines_path"].replace("\\", "/")
        write(self.state_path, json.dumps(state))
        self.assertEqual(init_agent_state.ensure_agent_state(self.project, self.vault), [])


def git_clone(path, remote=None):
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    if remote:
        subprocess.run(["git", "-C", str(path), "remote", "add", "origin", remote], check=True)
    return path


class ProjectIndexTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.vault = self.root / "vault"
        self.workspace = self.root / "workspace"
        self.memory = self.vault / "condensed memory" / "projects"
        self.memory.mkdir(parents=True)

    def entries_by_name(self, sources):
        return {entry["name"]: entry for entry in index_projects.build_index(sources)}

    def test_root_argument_indexes_every_folder_and_skips_files(self):
        git_clone(self.workspace / "my_clone", "git@github.com:gituser/my-app.git")
        git_clone(self.workspace / "Sem-Remote")
        (self.workspace / "sem_git").mkdir()
        (self.workspace / ".oculta").mkdir()
        write(self.workspace / "backup.bundle", "x")

        entries = self.entries_by_name({"roots": [str(self.workspace)]})

        self.assertEqual(set(entries), {"my_clone", "sem_remote", "sem_git"})
        self.assertEqual(entries["my_clone"]["repo"], "github.com/gituser/my-app")
        self.assertEqual(entries["sem_remote"]["repo"], "")
        self.assertEqual(entries["sem_git"]["repo"], "")
        self.assertEqual(entries["sem_git"]["path"], str(self.workspace / "sem_git"))

    def test_sources_come_from_plugin_settings(self):
        (self.workspace / "fica").mkdir(parents=True)
        (self.workspace / "excluido").mkdir()
        extra = self.root / "fora" / "extra-projeto"
        extra.mkdir(parents=True)
        write(self.vault / index_projects.PLUGIN_SETTINGS_RELATIVE, json.dumps({
            "roots": [str(self.workspace)],
            "extraProjects": [str(extra)],
            "excludedPaths": [str(self.workspace / "excluido")],
        }))

        sources = index_projects.read_sources(self.vault, [])

        self.assertEqual(set(self.entries_by_name(sources)), {"fica", "extra_projeto"})

    def test_worktree_next_to_the_clone_is_not_indexed(self):
        git_clone(self.workspace / "sample", "git@github.com:o/sample.git")
        worktree = self.workspace / "sample-wt-card"
        write(worktree / ".git", f"gitdir: {self.workspace / 'sample' / '.git' / 'worktrees' / 'card'}\n")

        entries = self.entries_by_name({"roots": [str(self.workspace)]})

        self.assertEqual(set(entries), {"sample"})

    def test_root_argument_ignores_plugin_settings(self):
        write(self.vault / index_projects.PLUGIN_SETTINGS_RELATIVE, json.dumps({"roots": ["/outra"]}))
        sources = index_projects.read_sources(self.vault, [str(self.workspace)])
        self.assertEqual(sources, {"roots": [str(self.workspace)], "extra": [], "excluded": []})

    def test_without_root_and_plugin_asks_for_root(self):
        with self.assertRaises(index_projects.ProjectIndexError) as context:
            index_projects.read_sources(self.vault, [])
        self.assertIn("--root", str(context.exception))

    def test_ssh_and_https_urls_normalize_to_the_same_slug(self):
        expected = "github.com/gituser/my-app"
        for url in (
            "git@github.com:gituser/my-app.git",
            "https://github.com/gituser/my-app",
            "https://token@github.com/GitUser/my-app/",
            "ssh://git@github.com/gituser/my-app.git",
        ):
            self.assertEqual(index_projects.normalize_repo_slug(url), expected, url)
        self.assertIsNone(index_projects.normalize_repo_slug(""))
        self.assertIsNone(index_projects.normalize_repo_slug("Local (sem remote configurado)"))

    def test_python_and_bash_normalize_repo_slug_agree(self):
        bash = shutil.which("bash")
        if bash is None:
            self.skipTest("bash não encontrado no PATH")
        urls = [
            "git@github.com:gituser/my-app.git",
            "https://github.com/gituser/my-app",
            "https://token@github.com/GitUser/my-app/",
            "https://github.com/o/r.git/",
            "ssh://git@github.com/o/r.git",
            "git+ssh://git@gitlab.com/grupo/sub/r.git",
            "http://host:8080/o/r",
            "git://github.com/o/r",
            "  https://github.com/o/r  ",
            "",
            "Local (sem remote configurado)",
            "github.com/r",
        ]
        library = (COMMANDS_LIB / "common.sh").read_text(encoding="utf-8")
        loop = 'for url in "$@"; do normalize_repo_slug "$url" || echo "<nenhum>"; done'
        result = subprocess.run(
            [bash, "-s", "--", *urls], input=f"{library}\n{loop}\n",
            capture_output=True, text=True, encoding="utf-8", check=True,
        )
        from_bash = result.stdout.splitlines()
        from_python = [index_projects.normalize_repo_slug(url) or "<nenhum>" for url in urls]
        self.assertEqual(len(from_bash), len(urls), result.stderr)
        self.assertEqual(dict(zip(urls, from_python)), dict(zip(urls, from_bash)))

    def test_diff_reports_added_changed_and_removed(self):
        previous = [
            {"name": "a", "path": "/w/a", "repo": ""},
            {"name": "b", "path": "/w/b", "repo": ""},
        ]
        current = [
            {"name": "a", "path": "/w/a", "repo": "github.com/o/a"},
            {"name": "c", "path": "/w/c", "repo": ""},
        ]
        added, changed, removed = index_projects.diff_index(previous, current)
        self.assertEqual([entry["name"] for entry in added], ["c"])
        self.assertEqual([entry["name"] for entry in changed], ["a"])
        self.assertEqual([entry["name"] for entry in removed], ["b"])

    def test_two_clones_prefer_the_one_with_memory(self):
        clones = [
            {"name": "sample", "path": "/w/sample", "repo": "github.com/o/sample"},
            {"name": "sample_preview", "path": "/w/sample-preview", "repo": "github.com/o/sample"},
        ]
        write(self.memory / "sample.md", "# memoria")
        chosen, ambiguous = index_projects.choose_clone(clones, self.memory)
        self.assertEqual(chosen["name"], "sample")
        self.assertEqual(ambiguous, [])
        self.assertEqual(index_projects.ambiguous_repos(clones, self.memory), {})

    def test_two_clones_without_single_memory_are_ambiguous_until_prefer(self):
        clones = [
            {"name": "sample", "path": str(self.root / "sample"), "repo": "github.com/o/sample"},
            {"name": "sample_preview", "path": str(self.root / "sample-preview"), "repo": "github.com/o/sample"},
        ]
        chosen, ambiguous = index_projects.choose_clone(clones, self.memory)
        self.assertIsNone(chosen)
        self.assertEqual(len(ambiguous), 2)
        self.assertIn("github.com/o/sample", index_projects.ambiguous_repos(clones, self.memory))

        write(self.memory / "sample.md", "a")
        write(self.memory / "sample_preview.md", "b")
        self.assertIsNone(index_projects.choose_clone(clones, self.memory)[0])

        chosen, _ = index_projects.choose_clone(clones, self.memory, str(self.root / "sample-preview"))
        self.assertEqual(chosen["name"], "sample_preview")

    def test_index_is_written_and_read_back(self):
        index_path = self.vault / index_projects.INDEX_RELATIVE
        entries = [{"name": "a", "path": "/w/a", "repo": ""}]
        index_projects.write_index(index_path, entries)
        self.assertEqual(index_projects.read_index(index_path), entries)
        self.assertEqual([path.name for path in index_path.parent.iterdir()], ["index.json"])

    def test_failed_index_write_leaves_no_temporary_and_keeps_old_index(self):
        index_path = self.vault / index_projects.INDEX_RELATIVE
        entries = [{"name": "a", "path": "/w/a", "repo": ""}]
        index_projects.write_index(index_path, entries)
        with self.assertRaises(TypeError):
            index_projects.write_index(index_path, [{"name": object()}])
        self.assertEqual(index_projects.read_index(index_path), entries)
        self.assertEqual([path.name for path in index_path.parent.iterdir()], ["index.json"])


class ResolveCardProjectTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.vault = self.root / "vault"
        self.memory = self.vault / "condensed memory" / "projects"
        self.clone = self.root / "workspace" / "my_clone"
        self.clone.mkdir(parents=True)
        index_projects.write_index(self.vault / index_projects.INDEX_RELATIVE, [
            {"name": "my_clone", "path": str(self.clone), "repo": "github.com/gituser/my-app"},
        ])

    def card(self, repo_line):
        path = self.vault / "board" / "2.in_progress" / "p" / "card.md"
        write(path, f"---\n{repo_line}\nwork_type: implementation\n---\n\n### Descrição\nrepo: falso\n")
        return path

    def resolve(self, card, cwd=None, prefer=None):
        return resolve_card_project.resolve_card_project(self.vault, card, cwd or self.root, prefer)

    def test_indexed_repo_with_other_name_resolves_to_clone_memory(self):
        result = self.resolve(self.card("repo: https://github.com/gituser/my-app.git"))
        self.assertEqual(result["repo"], "github.com/gituser/my-app")
        self.assertEqual(result["name"], "my_clone")
        self.assertEqual(result["memory_path"], str(self.memory / "my_clone.md"))
        self.assertEqual(result["project_path"], str(self.clone))
        self.assertFalse(result["same_as_cwd"])

    def test_same_as_cwd_inside_the_clone(self):
        inside = self.clone / "src"
        inside.mkdir()
        result = self.resolve(self.card("repo: git@github.com:gituser/my-app.git"), cwd=inside)
        self.assertTrue(result["same_as_cwd"])

    def test_repo_outside_index_without_plugin_asks_to_reindex(self):
        with self.assertRaises(resolve_card_project.ProjectResolutionError) as context:
            self.resolve(self.card("repo: https://github.com/outro/desconhecido"))
        self.assertIn("index_projects.py --root", str(context.exception))
        self.assertIn("não pôde ser refeito", str(context.exception))

    def test_fresh_clone_without_state_or_memory_is_found_by_reindexing(self):
        workspace = self.root / "workspace"
        git_clone(workspace / "Novo-Projeto", "git@github.com:gituser/novo-projeto.git")
        write(self.vault / index_projects.PLUGIN_SETTINGS_RELATIVE, json.dumps({"roots": [str(workspace)]}))

        result = self.resolve(self.card("repo: https://github.com/gituser/novo-projeto"))

        self.assertEqual(result["name"], "novo_projeto")
        self.assertEqual(result["project_path"], str(workspace / "Novo-Projeto"))
        self.assertFalse(Path(result["memory_path"]).exists())
        self.assertFalse((workspace / "Novo-Projeto" / ".agent_obsidian").exists())
        indexed = index_projects.read_index(self.vault / index_projects.INDEX_RELATIVE)
        self.assertIn("novo_projeto", [entry["name"] for entry in indexed])

    def test_moved_clone_is_found_by_reindexing(self):
        workspace = self.root / "workspace"
        moved = workspace / "my-clone-novo"
        self.clone.rename(moved)
        subprocess.run(["git", "init", "-q", str(moved)], check=True)
        subprocess.run(["git", "-C", str(moved), "remote", "add", "origin",
                        "git@github.com:gituser/my-app.git"], check=True)
        write(self.vault / index_projects.PLUGIN_SETTINGS_RELATIVE, json.dumps({"roots": [str(workspace)]}))

        result = self.resolve(self.card("repo: https://github.com/gituser/my-app"))

        self.assertEqual(result["project_path"], str(moved))
        self.assertEqual(result["name"], "my_clone_novo")

    def test_deleted_clone_without_plugin_is_not_returned(self):
        self.clone.rmdir()
        with self.assertRaises(resolve_card_project.ProjectResolutionError):
            self.resolve(self.card("repo: https://github.com/gituser/my-app"))

    def test_reindex_without_the_clone_still_fails(self):
        write(self.vault / index_projects.PLUGIN_SETTINGS_RELATIVE, json.dumps({"roots": [str(self.root / "workspace")]}))
        with self.assertRaises(resolve_card_project.ProjectResolutionError) as context:
            self.resolve(self.card("repo: https://github.com/outro/desconhecido"))
        self.assertIn("foi refeito", str(context.exception))

    def test_card_without_repo_stops_and_lists_projects_to_ask(self):
        cwd = git_clone(self.root / "vault-clone", "https://github.com/gituser/agent_obsidian.git")
        for repo_line in ("repo:", 'repo: ""', "work_type: report"):
            with self.subTest(repo_line=repo_line):
                with self.assertRaises(resolve_card_project.CardWithoutRepoError) as context:
                    self.resolve(self.card(repo_line), cwd=cwd)
                self.assertIn("Card sem repo:", str(context.exception))
                self.assertIn("- my_clone", str(context.exception))
                self.assertEqual(context.exception.exit_code, 3)

    def test_card_without_repo_exits_with_code_3(self):
        card = self.card("repo:")
        result = subprocess.run(
            [sys.executable, str(Path(resolve_card_project.__file__)), "--card", str(card), "--vault", str(self.vault)],
            capture_output=True, text=True, encoding="utf-8", cwd=self.root,
        )
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(result.stdout, "")

    def real_clone_with_worktree(self):
        main = git_clone(self.root / "workspace" / "My-Clone-Real", "git@github.com:gituser/my-app.git")
        git = ["git", "-C", str(main), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "base"], check=True)
        worktree = self.root / "workspace" / "my-clone-wt-card"
        subprocess.run([*git, "worktree", "add", "-q", "-b", "feature/card", str(worktree)], check=True)
        return main, worktree

    def test_session_in_worktree_resolves_to_the_worktree(self):
        main, worktree = self.real_clone_with_worktree()
        result = self.resolve(self.card("repo: https://github.com/gituser/my-app"), cwd=worktree)
        self.assertEqual(result["project_path"], str(worktree))
        self.assertTrue(result["same_as_cwd"])
        self.assertEqual(result["name"], "my_clone_real")
        self.assertEqual(result["memory_path"], str(self.memory / "my_clone_real.md"))

    def test_subfolder_of_worktree_resolves_to_its_toplevel(self):
        _, worktree = self.real_clone_with_worktree()
        inside = worktree / "src"
        inside.mkdir()
        result = self.resolve(self.card("repo: git@github.com:gituser/my-app.git"), cwd=inside)
        self.assertEqual(result["project_path"], str(worktree))
        self.assertTrue(result["same_as_cwd"])

    def test_checkout_of_another_repo_goes_through_the_index(self):
        other = git_clone(self.root / "vault-clone", "https://github.com/gituser/agent_obsidian.git")
        result = self.resolve(self.card("repo: https://github.com/gituser/my-app"), cwd=other)
        self.assertEqual(result["project_path"], str(self.clone))
        self.assertFalse(result["same_as_cwd"])

    def test_ambiguous_clones_require_prefer(self):
        other = self.root / "workspace" / "my-clone-wt"
        other.mkdir()
        index_projects.write_index(self.vault / index_projects.INDEX_RELATIVE, [
            {"name": "my_clone", "path": str(self.clone), "repo": "github.com/gituser/my-app"},
            {"name": "my_clone_wt", "path": str(other), "repo": "github.com/gituser/my-app"},
        ])
        card = self.card("repo: https://github.com/gituser/my-app")
        with self.assertRaises(resolve_card_project.ProjectResolutionError) as context:
            self.resolve(card)
        self.assertIn("--prefer", str(context.exception))
        self.assertEqual(self.resolve(card, prefer=str(other))["name"], "my_clone_wt")


class UnpublishedRepoTest(TempDirTest):
    PLANNED_ORIGIN = "https://github.com/gituser/new-app.git"

    def setUp(self):
        super().setUp()
        self.vault = self.root / "vault"
        self.clone = git_clone(self.root / "workspace" / "new-app", self.PLANNED_ORIGIN)
        index_projects.write_index(self.vault / index_projects.INDEX_RELATIVE, [index_projects.index_entry(self.clone)])
        self.card = self.vault / "board" / "1.not_started" / "SmartTV" / "card.md"
        write(self.card, "---\nrepo: github.com/gituser/new-app\nwork_type: implementation\n---\n")

    def mark(self, value):
        subprocess.run(["git", "-C", str(self.clone), "config", resolve_card_project.PUBLISH_MARKER_KEY, value], check=True)

    def resolve(self, cwd=None):
        return resolve_card_project.resolve_card_project(self.vault, self.card, cwd or self.root)

    def test_planned_origin_resolves_although_the_remote_does_not_exist(self):
        self.mark(resolve_card_project.PUBLISH_PENDING)
        result = self.resolve()
        self.assertEqual(result["project_path"], str(self.clone))
        self.assertTrue(result["unpublished"])

    def test_clone_without_marker_is_published(self):
        self.assertFalse(self.resolve()["unpublished"])

    def test_marker_with_another_value_is_published(self):
        self.mark("done")
        self.assertFalse(self.resolve()["unpublished"])

    def test_worktree_of_an_unpublished_clone_keeps_the_marker(self):
        self.mark(resolve_card_project.PUBLISH_PENDING)
        git = ["git", "-C", str(self.clone), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "base"], check=True)
        worktree = self.root / "workspace" / "new-app-wt-card"
        subprocess.run([*git, "worktree", "add", "-q", "-b", "feature/card", str(worktree)], check=True)
        result = self.resolve(cwd=worktree)
        self.assertEqual(result["project_path"], str(worktree))
        self.assertTrue(result["unpublished"])


if __name__ == "__main__":
    unittest.main()
