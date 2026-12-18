#!/usr/bin/env python3
"""Testes da checagem de nomes pessoais (scripts/check_public_names.py).

Executar:
  python scripts/test_check_public_names.py

Rodam em repositorios Git temporarios, com commits reais passando pelos hooks;
nao tocam no vault nem usam rede.
"""

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import check_public_names as check  # noqa: E402

INDEX = [
    {"name": "secret_app", "path": "/w/secret_app", "repo": "github.com/user/hidden.backend"},
    {"name": "agent_obsidian", "path": "/w/agent_obsidian", "repo": "github.com/user/agent_obsidian"},
    {"name": "abc", "path": "/w/abc", "repo": ""},
]


class PublicNamesTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repository = Path(temporary.name).resolve() / "vault"
        self.projects = self.repository / "condensed memory" / "projects"
        self.projects.mkdir(parents=True)
        (self.repository / "scripts").mkdir()
        for script in ("check_public_names.py", "detect_project.py"):
            shutil.copy(SCRIPTS / script, self.repository / "scripts" / script)
        self.git("init", "--initial-branch=main")
        self.git("config", "user.name", "teste")
        self.git("config", "user.email", "teste@example.com")
        self.write(".gitignore", "condensed memory/\n__pycache__/\n")
        self.write_index(INDEX)
        self.git("add", ".")
        self.git("commit", "-m", "inicio")

    def git(self, *arguments, expected=0):
        result = subprocess.run(["git", "-C", str(self.repository), *arguments], capture_output=True)
        output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
        if expected == 0:
            self.assertEqual(0, result.returncode, output)
        else:
            self.assertNotEqual(0, result.returncode, output)
        return output

    def write(self, name, content):
        path = self.repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def write_index(self, entries):
        (self.projects / "index.json").write_text(json.dumps(entries), encoding="utf-8")

    def write_private_names(self, content):
        (self.projects / "private-names.json").write_text(content, encoding="utf-8")

    def run_check(self, *arguments):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(io.StringIO()), \
                unittest.mock.patch.object(check, "configure_output"):
            code = check.main(list(arguments), self.repository)
        return code, errors.getvalue()

    def check_staged(self, name, content):
        self.write(name, content)
        self.git("add", name)
        return self.run_check("--staged")


class StagedTest(PublicNamesTestCase):
    def test_reports_file_and_line_of_new_name(self):
        code, output = self.check_staged("README.md", "um\ndois\nveja o secret_app\n")
        self.assertEqual(1, code)
        self.assertIn("README.md:3 → secret_app", output)

    def test_finds_repository_name_and_spelling_variations(self):
        for text in ("hidden.backend", "Secret-App", "SecretApp", "secret app", "secret_app_wt"):
            with self.subTest(text=text):
                self.assertEqual(1, self.check_staged("README.md", text)[0])

    def test_ignores_part_of_word_short_name_and_public_project(self):
        self.assertEqual(0, self.check_staged("README.md", "supersecretapps abc agent_obsidian\n")[0])

    def test_removing_a_name_is_allowed(self):
        self.check_staged("README.md", "secret_app\n")
        self.git("commit", "-m", "antigo")
        self.assertEqual((0, ""), self.check_staged("README.md", "my_app\n"))

    def test_added_line_that_looks_like_diff_header_is_checked(self):
        code, output = self.check_staged("README.md", "++ b/secret_app\n")
        self.assertEqual(1, code)
        self.assertIn("README.md:1", output)

    def test_checks_path_and_branch(self):
        self.assertIn("caminho → secret_app", self.check_staged("docs/secret_app.md", "texto\n")[1])
        self.git("checkout", "-b", "feature/secret-app")
        self.assertIn("branch → secret_app", self.run_check("--staged")[1])


class LocalNamesTest(PublicNamesTestCase):
    def test_alias_is_blocked_and_exception_is_allowed(self):
        self.write_private_names('{"aliases": ["Nice Name"], "exceptions": ["secret-app"]}')
        self.assertEqual(1, self.check_staged("README.md", "nice-name\n")[0])
        self.assertEqual(0, self.check_staged("README.md", "secret_app\n")[0])

    def test_missing_index_warns_and_allows(self):
        (self.projects / "index.json").unlink()
        code, output = self.check_staged("README.md", "secret_app\n")
        self.assertEqual(0, code)
        self.assertIn("Sem índice", output)

    def test_malformed_local_file_is_an_error(self):
        self.write_private_names("{")
        code, output = self.check_staged("README.md", "texto\n")
        self.assertEqual(2, code)
        self.assertIn("private-names.json", output)


class HooksTest(PublicNamesTestCase):
    def setUp(self):
        super().setUp()
        self.hooks = self.repository / ".git" / "hooks"

    def install(self):
        self.assertEqual(0, self.run_check("--install-hooks")[0])

    def test_commit_is_blocked_by_content_and_by_message(self):
        self.install()
        self.write("README.md", "secret_app\n")
        self.git("add", "README.md")
        self.assertIn("README.md:1", self.git("commit", "-m", "docs: muda", expected=1))
        self.write("README.md", "my_app\n")
        self.git("add", "README.md")
        self.assertIn("mensagem:1", self.git("commit", "-m", "docs: cita secret_app", expected=1))
        self.git("commit", "-m", "docs: muda")

    def test_message_comments_are_ignored(self):
        self.write("message.txt", f"docs: muda\n# secret_app\n# {check.SCISSORS}\nsecret_app\n")
        self.assertEqual(0, self.run_check("--message", str(self.repository / "message.txt"))[0])

    def test_worktree_uses_index_of_main_clone(self):
        self.install()
        worktree = self.repository.parent / "vault-wt"
        self.git("worktree", "add", "-b", "outra", str(worktree))
        (worktree / "README.md").write_text("secret_app\n", encoding="utf-8")
        self.git("-C", str(worktree), "add", "README.md")
        self.assertIn("secret_app", self.git("-C", str(worktree), "commit", "-m", "docs: muda", expected=1))

    def test_branch_without_the_script_still_commits(self):
        self.install()
        self.git("rm", "-q", "scripts/check_public_names.py")
        self.git("commit", "-m", "chore: remove")

    def test_existing_user_hook_is_preserved(self):
        self.hooks.mkdir(exist_ok=True)
        (self.hooks / "pre-commit").write_text("#!/bin/sh\necho meu\n", encoding="utf-8")
        self.assertEqual(1, self.run_check("--install-hooks")[0])
        self.assertIn("echo meu", (self.hooks / "pre-commit").read_text(encoding="utf-8"))
        self.assertIn(check.HOOK_MARKER, (self.hooks / "commit-msg").read_text(encoding="utf-8"))

    def test_reinstall_is_idempotent(self):
        self.install()
        first = (self.hooks / "pre-commit").read_bytes()
        self.install()
        self.assertEqual(first, (self.hooks / "pre-commit").read_bytes())

    def test_custom_hooks_path_is_not_touched(self):
        self.git("config", "core.hooksPath", "meus-hooks")
        self.assertEqual(2, self.run_check("--install-hooks")[0])
        self.assertFalse((self.repository / "meus-hooks").exists())


if __name__ == "__main__":
    unittest.main()
