#!/usr/bin/env python3
"""Testes do instalador (scripts/install.py).

Executar:
  python scripts/test_install.py

Rodam sobre pastas temporárias e repositórios Git locais: nenhum teste toca o
HOME, o vault, o Obsidian ou as variáveis de ambiente reais, nem usa rede. A
gravação de variável e a build do plugin são injetadas.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import install  # noqa: E402

GIT_IDENTITY = ["-c", "user.name=teste", "-c", "user.email=teste@example.com"]
BUILD_OUTPUT = {"main.js": "// build nova", "manifest.json": '{"id": "dashboard-agent-obsidian"}', "styles.css": "/* css */"}


def git(repository, *arguments):
    code, output = install.run_command(["git", *GIT_IDENTITY, "-C", str(repository), *arguments])
    assert code == 0, f"git {arguments} falhou: {output}"
    return output


def commit_file(repository, name, content):
    (Path(repository) / name).write_text(content, encoding="utf-8")
    git(repository, "add", name)
    git(repository, "commit", "-m", f"adiciona {name}")


def make_origin_with_clone(parent, clone_name):
    origin = Path(parent) / f"{clone_name}-origin.git"
    seed = Path(parent) / f"{clone_name}-seed"
    install.run_command(["git", "init", "--bare", "--initial-branch=main", str(origin)])
    install.run_command(["git", "init", "--initial-branch=main", str(seed)])
    commit_file(seed, "README.md", "inicio")
    git(seed, "remote", "add", "origin", str(origin))
    git(seed, "push", "origin", "main")
    clone = Path(parent) / clone_name
    install.run_command(["git", "clone", str(origin), str(clone)])
    return origin, seed, clone


class FakeToolchain:
    def __init__(self, build_fails=False):
        self.commands = []
        self.build_fails = build_fails

    def __call__(self, command, cwd=None):
        self.commands.append(command)
        if command[0] == "node":
            return 0, "v20.10.0"
        if command[:2] == ["npm", "ci"]:
            return 0, ""
        if command[:3] == ["npm", "run", "build"]:
            return self.fake_build(Path(cwd))
        if command[0] == sys.executable:
            return 0, "indice gerado"
        return install.run_command(command, cwd)

    def fake_build(self, worktree):
        if self.build_fails:
            return 1, "erro de compilação"
        for name, content in BUILD_OUTPUT.items():
            (worktree / name).write_text(content, encoding="utf-8")
        return 0, ""


class InstallTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.written_variables = []
        self.toolchain = FakeToolchain()

    def make_context(self, vault=None, variables=None, answers=(), **options):
        answers = list(answers)
        return install.Context(
            vault=Path(vault or self.root / "vault"),
            home=self.root / "home",
            variables=variables or {},
            ask=lambda question: answers.pop(0) if answers else "n",
            run=self.toolchain,
            write_variable=lambda name, value: self.written_variables.append((name, value)) or "gravada no teste",
            **options,
        )


class UpdateVaultTest(InstallTestCase):
    def setUp(self):
        super().setUp()
        self.origin, self.seed, self.vault = make_origin_with_clone(self.root, "vault")
        commit_file(self.seed, "novo.md", "chegou")
        git(self.seed, "push", "origin", "main")

    def test_pulls_when_on_default_branch_with_clean_tree(self):
        outcome = install.update_vault(self.make_context(vault=self.vault))
        self.assertEqual(install.DONE, outcome.status)
        self.assertTrue((self.vault / "novo.md").exists())

    def test_skips_pull_with_dirty_tree(self):
        (self.vault / "README.md").write_text("alterado", encoding="utf-8")
        outcome = install.update_vault(self.make_context(vault=self.vault))
        self.assertEqual(install.SKIPPED, outcome.status)
        self.assertFalse((self.vault / "novo.md").exists())

    def test_skips_pull_outside_default_branch(self):
        git(self.vault, "checkout", "-b", "feature/x")
        outcome = install.update_vault(self.make_context(vault=self.vault))
        self.assertEqual(install.SKIPPED, outcome.status)
        self.assertIn("feature/x", outcome.detail)
        self.assertFalse((self.vault / "novo.md").exists())

    def test_dry_run_plans_without_pulling(self):
        outcome = install.update_vault(self.make_context(vault=self.vault, dry_run=True))
        self.assertEqual(install.PLANNED, outcome.status)
        self.assertFalse((self.vault / "novo.md").exists())

    def test_skips_when_vault_has_no_remote(self):
        local = self.root / "local"
        install.run_command(["git", "init", "--initial-branch=main", str(local)])
        outcome = install.update_vault(self.make_context(vault=local))
        self.assertEqual(install.SKIPPED, outcome.status)


class VaultVariableTest(InstallTestCase):
    def test_skips_when_already_pointing_to_vault(self):
        context = self.make_context(variables={install.VAULT_ENV_NAME: str(self.root / "vault")})
        self.assertEqual(install.SKIPPED, install.ensure_vault_variable(context).status)
        self.assertEqual([], self.written_variables)

    def test_writes_after_confirmation_when_diverging(self):
        context = self.make_context(variables={install.VAULT_ENV_NAME: "/outro"}, answers=["s"])
        self.assertEqual(install.DONE, install.ensure_vault_variable(context).status)
        self.assertEqual([(install.VAULT_ENV_NAME, str(self.root / "vault"))], self.written_variables)

    def test_does_not_write_when_refused(self):
        context = self.make_context(answers=["n"])
        self.assertEqual(install.SKIPPED, install.ensure_vault_variable(context).status)
        self.assertEqual([], self.written_variables)

    def test_yes_writes_without_asking(self):
        context = self.make_context(assume_yes=True)
        context.ask = lambda question: self.fail("não deveria perguntar")
        self.assertEqual(install.DONE, install.ensure_vault_variable(context).status)

    def test_dry_run_does_not_write(self):
        context = self.make_context(assume_yes=True, dry_run=True)
        self.assertEqual(install.PLANNED, install.ensure_vault_variable(context).status)
        self.assertEqual([], self.written_variables)

    def test_shell_profile_replaces_previous_line(self):
        home = self.root / "home"
        home.mkdir()
        (home / ".bashrc").write_text('alias a=b\nexport OBSIDIAN_VAULT_PATH="/velho"\n', encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            install.write_shell_profile(home, install.VAULT_ENV_NAME, "/novo")
        profiles = [home / ".bashrc", home / ".zshrc"]
        content = "".join(path.read_text(encoding="utf-8") for path in profiles if path.exists())
        self.assertIn('export OBSIDIAN_VAULT_PATH="/novo"', content)
        self.assertNotIn("/velho", content)
        self.assertIn("alias a=b", content)


class DashboardTest(InstallTestCase):
    def setUp(self):
        super().setUp()
        self.origin, self.seed, self.clone = make_origin_with_clone(self.root, install.DASHBOARD_FOLDER)
        self.context = self.make_context(vault=self.root / "vault")
        self.context.vault.mkdir()

    def test_installs_files_from_origin_main_without_touching_clone_branch(self):
        git(self.clone, "checkout", "-b", "feature/trabalho")
        commit_file(self.clone, "so-na-feature.md", "nao deve ir")
        commit_file(self.seed, "novo-na-main.md", "main nova")
        git(self.seed, "push", "origin", "main")

        outcome = install.install_dashboard(self.context)

        self.assertEqual(install.DONE, outcome.status, outcome.detail)
        for name, content in BUILD_OUTPUT.items():
            self.assertEqual(content, (self.context.plugin_dir / name).read_text(encoding="utf-8"))
        self.assertEqual("feature/trabalho", git(self.clone, "branch", "--show-current"))
        self.assertEqual(1, len(git(self.clone, "worktree", "list").splitlines()))

    def test_keeps_existing_data_json(self):
        self.context.plugin_dir.mkdir(parents=True)
        (self.context.plugin_dir / "data.json").write_text('{"opcao": 1}', encoding="utf-8")
        install.install_dashboard(self.context)
        self.assertEqual('{"opcao": 1}', (self.context.plugin_dir / "data.json").read_text(encoding="utf-8"))

    def test_removes_worktree_when_build_fails(self):
        self.toolchain.build_fails = True
        with self.assertRaises(RuntimeError):
            install.install_dashboard(self.context)
        self.assertEqual(1, len(git(self.clone, "worktree", "list").splitlines()))
        self.assertFalse(self.context.plugin_dir.exists())

    def test_clones_next_to_vault_when_missing(self):
        self.context.dashboard_url = str(self.origin)
        for path in (self.clone,):
            install.shutil.rmtree(path, onerror=lambda function, target, error: (Path(target).chmod(0o700), function(target)))
        outcome = install.install_dashboard(self.context)
        self.assertEqual(install.DONE, outcome.status, outcome.detail)
        self.assertTrue((self.clone / ".git").exists())

    def test_dry_run_writes_nothing(self):
        self.context.dry_run = True
        outcome = install.install_dashboard(self.context)
        self.assertEqual(install.PLANNED, outcome.status)
        self.assertFalse(self.context.plugin_dir.exists())
        self.assertEqual([], [command for command in self.toolchain.commands if command[0] == "npm"])


class EnablePluginTest(InstallTestCase):
    def setUp(self):
        super().setUp()
        self.context = self.make_context(vault=self.root / "vault")
        self.file = self.context.community_plugins_file

    def read(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def test_creates_file_when_missing(self):
        outcome = install.enable_plugin(self.context)
        self.assertEqual(install.DONE, outcome.status)
        self.assertEqual([install.PLUGIN_ID], self.read())

    def test_preserves_existing_plugins(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text('["kanban", "dataview"]', encoding="utf-8")
        install.enable_plugin(self.context)
        self.assertEqual(["kanban", "dataview", install.PLUGIN_ID], self.read())

    def test_does_not_duplicate(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text(json.dumps(["kanban", install.PLUGIN_ID]), encoding="utf-8")
        outcome = install.enable_plugin(self.context)
        self.assertEqual(install.SKIPPED, outcome.status)
        self.assertEqual(["kanban", install.PLUGIN_ID], self.read())

    def test_rejects_malformed_file_without_overwriting(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text('{"nao": "lista"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            install.enable_plugin(self.context)
        self.assertEqual('{"nao": "lista"}', self.file.read_text(encoding="utf-8"))


class NameCheckTest(InstallTestCase):
    def setUp(self):
        super().setUp()
        self.vault = self.root / "vault"
        (self.vault / ".git").mkdir(parents=True)

    def installed(self):
        return any("--install-hooks" in command for command in self.toolchain.commands)

    def test_installs_hooks_after_confirmation(self):
        outcome = install.install_name_check(self.make_context(answers=["s"]))
        self.assertEqual(install.DONE, outcome.status)
        self.assertTrue(self.installed())

    def test_does_not_install_when_refused(self):
        outcome = install.install_name_check(self.make_context(answers=["n"]))
        self.assertEqual(install.SKIPPED, outcome.status)
        self.assertFalse(self.installed())

    def test_skips_vault_without_git(self):
        (self.vault / ".git").rmdir()
        self.assertEqual(install.SKIPPED, install.install_name_check(self.make_context()).status)
        self.assertFalse(self.installed())


class GlobalInstructionsStepTest(InstallTestCase):
    def setUp(self):
        super().setUp()
        (self.root / "home" / ".gemini").mkdir(parents=True)
        self.file = self.root / "home" / ".gemini" / "GEMINI.md"
        self.file.with_name("settings.json").write_text("{}", encoding="utf-8")

    def run_step(self, **options):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            outcome = install.install_global_instructions(self.make_context(variables={}, **options))
        return outcome, output.getvalue()

    def test_shows_the_block_and_writes_after_confirmation(self):
        outcome, output = self.run_step(answers=["s"])
        self.assertEqual(install.DONE, outcome.status)
        self.assertIn("create-card", output)
        self.assertIn("create-card", self.file.read_text(encoding="utf-8"))

    def test_does_not_write_when_refused_or_in_dry_run(self):
        self.assertEqual(install.SKIPPED, self.run_step(answers=["n"])[0].status)
        self.assertEqual(install.PLANNED, self.run_step(dry_run=True)[0].status)
        self.assertFalse(self.file.exists())

    def test_does_not_ask_again_when_current(self):
        self.run_step(answers=["s"])
        self.assertEqual(install.SKIPPED, self.run_step()[0].status)


class DryRunPlanTest(InstallTestCase):
    def test_plan_lists_every_step_and_writes_nothing(self):
        vault = self.root / "vault"
        vault.mkdir()
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = install.main(["--dry-run"], variables={}, run=self.toolchain, home=self.root / "home", vault=vault,
                                write_variable=lambda name, value: self.fail("não deveria gravar"))
        output = buffer.getvalue()
        self.assertEqual(0, code)
        for step in ("OBSIDIAN_VAULT_PATH", "Skills", "Plugin do dashboard", "Plugin habilitado", "Índice de projetos",
                     "Checagem de nomes", "Instruções gerais"):
            self.assertIn(step, output)
        self.assertEqual([str(vault)], [str(path) for path in self.root.iterdir() if path.name == "vault"])
        self.assertFalse((self.root / "home").exists())
        self.assertFalse((vault / ".obsidian").exists())

    def test_unknown_option_prints_usage(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(2, install.main(["--outra"]))


if __name__ == "__main__":
    unittest.main()
