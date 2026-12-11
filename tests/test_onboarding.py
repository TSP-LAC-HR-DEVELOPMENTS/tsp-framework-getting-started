import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("onboarding", ROOT / "onboarding/onboarding.py")
kit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kit)
build_spec = importlib.util.spec_from_file_location("build_site", ROOT / "tools/build_site.py")
builder = importlib.util.module_from_spec(build_spec)
build_spec.loader.exec_module(builder)


class IdentityTests(unittest.TestCase):
    def test_naming_matches_public_contract(self):
        self.assertEqual(kit.repository_name("RWE", "INT_TSP_018", "Employee réplication"), "RWE_INT_TSP_018_Employee-replication")
        self.assertEqual(kit.repository_name("Client.A", "INT-01", "Tax / form"), "Client.A_INT-01_Tax-form")

    def test_invalid_identifiers_never_become_commands_or_paths(self):
        for invalid in ("../other", "bad space", "$(whoami)", "--help", "a/b", "a.", ""):
            with self.subTest(invalid=invalid), self.assertRaises(kit.OnboardingError):
                kit.repository_name(invalid, "INT-01", "Name")
        for invalid in ("other/repo", kit.ORG + "/../../other", kit.ORG + "/--help", kit.ORG + "/repo;command", "https://github.com/" + kit.ORG + "/name"):
            with self.subTest(invalid=invalid), self.assertRaises(kit.OnboardingError):
                kit.validate_repository(invalid)
        with self.assertRaises(kit.OnboardingError):
            kit.repository_name("TSP", "ID", "x" * 100)

    def test_origin_only_accepts_expected_github_hosts(self):
        name = kit.ORG + "/DEMO_INT-01_Name"
        for url in ("https://github.com/" + name + ".git", "git@github.com:" + name + ".git", "ssh://git@github.com/" + name):
            self.assertEqual(kit.origin_repository(url), name)
        self.assertIsNone(kit.origin_repository("https://github.com.evil.test/" + name))
        self.assertIsNone(kit.origin_repository("https://token@github.com/" + name))


class DiagnosticTests(unittest.TestCase):
    def simulate(self, *, member=True, write=True, private=True, clone=True, installed=True):
        def api(endpoint):
            if endpoint == "user":
                return {"login": "synthetic-consultant"}
            if endpoint.startswith("user/memberships/"):
                return {"state": "active" if member else "pending"}
            return {"permissions": {"push": write}, "private": private}

        def git(args, **kwargs):
            if "config" in args:
                return 0, "configured"
            return (0, "sha HEAD") if clone else (1, "")

        return patch.multiple(kit, github_json=api, git=git,
                              run=lambda *a, **kw: (0, ""),
                              code_command=lambda args: (0, "\n".join(kit.EXTENSIONS.values()) if installed else ""))

    def test_installed_tools_do_not_prove_codex_or_sap_access(self):
        with self.simulate():
            report = kit.diagnose(abap=True)
        self.assertFalse(report["automated_checks_passed"])  # optional ABAP choice makes extension required
        self.assertTrue(all(x["status"] == "NEEDS_CONFIRMATION" for x in report["manual_checks"]))
        self.assertTrue(any(x["id"] == "sap_connection" for x in report["manual_checks"]))

    def test_project_permission_and_clone_are_separate(self):
        for options, failed in (({"write": False}, "repo_write"), ({"clone": False}, "repo_clone"),
                                ({"member": False}, "github_org"), ({"private": False}, "repo_private")):
            with self.subTest(options=options), self.simulate(**options):
                report = kit.diagnose(kit.ORG + "/DEMO_INT-01_Name")
                self.assertFalse(report["automated_checks_passed"])
                self.assertEqual(next(x["status"] for x in report["checks"] if x["id"] == failed), "ACTION_NEEDED")

    def test_observation_never_installs_signs_in_or_pushes(self):
        calls = []
        def recording_run(args, **kwargs):
            calls.append([str(x) for x in args])
            if "api" in args:
                return 0, json.dumps({"login": "demo", "state": "active", "permissions": {"push": True}, "private": True})
            if "config" in args:
                return 0, "configured"
            if "--list-extensions" in args:
                return 0, "\n".join(kit.EXTENSIONS.values())
            return 0, "sha HEAD"
        with patch.object(kit, "run", side_effect=recording_run), patch.object(kit, "executable", side_effect=lambda n: n), patch.object(kit, "windows_code_entrypoint", return_value=["code"]):
            report = kit.diagnose(kit.ORG + "/DEMO_INT-01_Name")
        self.assertTrue(report["automated_checks_passed"])
        flattened = [arg for call in calls for arg in call]
        for mutation in ("install", "--install-extension", "login", "setup-git", "push", "clone", "create"):
            self.assertNotIn(mutation, flattened)
        self.assertFalse(any("/sap/" in arg or "localhost" in arg for arg in flattened))

    def test_run_redacts_errors_and_never_uses_shell(self):
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired(["gh"], 45)) as child:
            self.assertEqual(kit.run(["gh", "api", "user"]), (1, ""))
            self.assertNotIn("shell", child.call_args.kwargs)
            self.assertEqual(child.call_args.kwargs["env"]["GIT_TERMINAL_PROMPT"], "0")

    def test_report_does_not_include_environment_secrets(self):
        with patch.dict(kit.os.environ, {"GH_TOKEN": "synthetic-secret-never-report"}), self.simulate():
            report = kit.diagnose()
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            destination = Path(temp) / "nested/readiness.json"
            kit.write_report(report, destination)
            text = destination.read_text()
            self.assertNotIn("synthetic-secret", text)
            self.assertNotIn("GH_TOKEN", text)

    def test_missing_tools_generate_actions_instead_of_exceptions(self):
        with patch.object(kit, "run", return_value=(1, "")), patch.object(kit, "code_command", return_value=(1, "")):
            report = kit.diagnose()
        self.assertFalse(report["automated_checks_passed"])
        self.assertTrue(all(x["fix"] for x in report["checks"] if x["status"] == "ACTION_NEEDED"))


class ProjectTests(unittest.TestCase):
    def test_wrong_existing_folder_is_never_reused(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(kit, "git", return_value=(0, "wrong-folder")):
            with self.assertRaises(kit.OnboardingError):
                kit.verify_local_project(Path(temp), kit.ORG + "/DEMO_INT-01_Name")

    def test_real_git_origin_and_framework_markers(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            subprocess.run(["git", "init", str(project)], check=True, capture_output=True)
            repository = kit.ORG + "/DEMO_INT-01_Name"
            subprocess.run(["git", "-C", str(project), "remote", "add", "origin", f"https://github.com/{repository}.git"], check=True)
            for name in ("AGENTS.md", ".framework/PROTOCOL.md", "requirements.txt"):
                file = project / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("synthetic fixture")
            kit.verify_local_project(project, repository)
            with self.assertRaises(kit.OnboardingError):
                kit.verify_local_project(project, kit.ORG + "/other")

    def test_existing_incomplete_environment_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            (project / ".venv").mkdir()
            marker = project / ".venv/keep.txt"
            marker.write_text("preserve")
            with self.assertRaises(kit.OnboardingError), patch.object(kit, "run") as child:
                kit.prepare_environment(project)
            child.assert_not_called()
            self.assertEqual(marker.read_text(), "preserve")

    def test_pip_targets_project_environment_and_local_ignore_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            interpreter = kit.venv_python(project)
            interpreter.parent.mkdir(parents=True)
            interpreter.touch()
            (project / ".venv/pyvenv.cfg").touch()
            (project / "requirements.txt").write_text("PyYAML>=6,<7\n")
            with patch.object(kit, "run", return_value=(0, "")) as child, patch.object(kit, "git", return_value=(0, ".git/info/exclude")):
                kit.prepare_environment(project)
                kit.prepare_environment(project)
            calls = child.call_args_list
            self.assertEqual(calls[0].args[0], [interpreter, "-m", "pip", "install", "-r", project / "requirements.txt"])
            self.assertEqual((project / ".git/info/exclude").read_text().count("/.venv/"), 1)

    def test_changed_template_blocks_creation_before_remote_mutation(self):
        answers = ["2", "DEMO", "INT-01", "Synthetic", ""]
        with patch("builtins.input", side_effect=answers), patch.object(kit, "executable", side_effect=lambda n: n), patch.object(kit, "github_json", return_value={"sha": "different"}), patch.object(kit, "gh") as remote:
            with self.assertRaises(kit.OnboardingError):
                kit.project_flow()
            remote.assert_not_called()

    def test_create_requires_exact_explicit_confirmation(self):
        answers = ["2", "DEMO", "INT-01", "Synthetic", "", "no"]
        with patch("builtins.input", side_effect=answers), patch.object(kit, "executable", side_effect=lambda n: n), patch.object(kit, "github_json", return_value={"sha": kit.TEMPLATE_SHA}), patch.object(kit, "gh") as remote:
            kit.project_flow()
            remote.assert_not_called()

    def test_real_environment_uses_local_pip_and_stays_out_of_git(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            subprocess.run(["git", "init", str(project)], check=True, capture_output=True)
            (project / "requirements.txt").write_text("# Offline isolation fixture\n")
            state = project / "state-untouched.txt"
            state.write_text("unchanged")
            with patch.dict(kit.os.environ, {"PIP_NO_INDEX": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_INPUT": "1"}):
                interpreter = kit.prepare_environment(project)
            result = subprocess.run([interpreter, "-c", "import sys; print(sys.prefix)"], text=True, check=True, capture_output=True)
            self.assertEqual(Path(result.stdout.strip()).resolve(), (project / ".venv").resolve())
            status = subprocess.run(["git", "-C", str(project), "status", "--porcelain", "--untracked-files=all"], text=True, check=True, capture_output=True)
            self.assertNotIn(".venv", status.stdout)
            self.assertEqual(state.read_text(), "unchanged")


class SetupTests(unittest.TestCase):
    def test_vscode_failure_is_reported_before_asking_about_abap(self):
        with patch.object(kit, "executable", side_effect=lambda n: n), \
             patch.object(kit, "code_command", return_value=(1, "VS Code's active launcher points to missing files.")), \
             patch("builtins.input") as prompt:
            with self.assertRaisesRegex(kit.OnboardingError, "active launcher points to missing files"):
                kit.setup()
            prompt.assert_not_called()

    def test_optional_abap_yes_or_no_can_proceed_past_extension_listing(self):
        for abap in (False, True):
            installed = list(kit.EXTENSIONS.values()) + ([kit.ABAP_EXTENSION] if abap else [])
            with self.subTest(abap=abap), patch("builtins.input", side_effect=["y" if abap else "n", "y", "n"]), \
                 patch.object(kit, "executable", side_effect=lambda n: n), \
                 patch.object(kit, "code_command", return_value=(0, "\n".join(installed))), \
                 patch.object(kit, "git", return_value=(0, "existing-identity")), \
                 patch.object(kit, "github_json", return_value={"login": "synthetic-consultant"}), \
                 patch.object(kit, "gh") as remote, patch.object(kit, "diagnose", return_value={"automated_checks_passed": True}), \
                 patch.object(kit, "write_report"):
                self.assertTrue(kit.setup())
                remote.assert_not_called()

    def test_setup_preserves_existing_identity_and_does_not_reauthenticate(self):
        answers = ["n", "y", "n"]  # no ABAP, correct account, keep credential helper
        with patch("builtins.input", side_effect=answers), patch.object(kit, "executable", side_effect=lambda n: n), \
             patch.object(kit, "code_command", return_value=(0, "\n".join(kit.EXTENSIONS.values()))) as code, \
             patch.object(kit, "git", return_value=(0, "existing-identity")) as git, \
             patch.object(kit, "github_json", return_value={"login": "synthetic-consultant"}), \
             patch.object(kit, "gh") as gh, patch.object(kit, "diagnose", return_value={"automated_checks_passed": True}), \
             patch.object(kit, "write_report"):
            self.assertTrue(kit.setup())
        self.assertEqual(code.call_count, 1)
        gh.assert_not_called()
        self.assertTrue(all("--get" in call.args[0] for call in git.call_args_list))

    def test_wrong_account_stops_before_credential_configuration(self):
        with patch("builtins.input", side_effect=["n", "n"]), patch.object(kit, "executable", side_effect=lambda n: n), \
             patch.object(kit, "code_command", return_value=(0, "\n".join(kit.EXTENSIONS.values()))), \
             patch.object(kit, "git", return_value=(0, "existing-identity")), \
             patch.object(kit, "github_json", return_value={"login": "wrong-account"}), patch.object(kit, "gh") as remote:
            with self.assertRaises(kit.OnboardingError):
                kit.setup()
            remote.assert_not_called()


class PackageTests(unittest.TestCase):
    def test_download_is_complete_reproducible_and_executable(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            destination = builder.build(Path(temp))
            archive = destination / "downloads/tsp-framework-setup.zip"
            before = archive.read_bytes()
            builder.build(Path(temp))
            self.assertEqual(before, archive.read_bytes())
            with zipfile.ZipFile(archive) as contents:
                self.assertEqual(len(contents.namelist()), len(builder.KIT_FILES))
                launcher = contents.getinfo("tsp-framework-setup/Start-macOS.command")
                self.assertTrue((launcher.external_attr >> 16) & 0o111)
                self.assertFalse(any("__pycache__" in name for name in contents.namelist()))
            digest = builder.hashlib.sha256(before).hexdigest()
            self.assertIn(digest, archive.with_suffix(".zip.sha256").read_text())


@unittest.skipIf(sys.platform == "win32", "Bash launcher is checked on macOS/Linux")
class MacLauncherTests(unittest.TestCase):
    def test_existing_installations_skip_package_manager_and_check_never_installs(self):
        for action in ("setup", "check"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as temp:
                tools = Path(temp)
                trace = tools / "trace"
                scripts = {
                    "uname": "printf 'Darwin\\n'",
                    "git": "printf 'git version fixture\\n'",
                    "gh": "exit 0", "code": "exit 0",
                    "python3.13": 'printf "%s\\n" "$*" >> "$TSP_TEST_TRACE"; exit 0',
                    "brew": 'printf "unexpected-install\\n" >> "$TSP_TEST_TRACE"; exit 99',
                }
                for name, body in scripts.items():
                    file = tools / name
                    file.write_text("#!/bin/bash\n" + body + "\n")
                    file.chmod(0o755)
                # Launcher's standard Homebrew paths come first; patch a copy to keep this test isolated.
                launcher = (ROOT / "onboarding/setup-macos.sh").read_text().replace(
                    'export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"', 'export PATH="$TSP_TEST_BIN:/usr/bin:/bin"')
                script = tools / "setup-macos.sh"
                script.write_text(launcher)
                result = subprocess.run(["/bin/bash", str(script), action], input="YES\n", text=True,
                                        capture_output=True, env={**kit.os.environ, "TSP_TEST_TRACE": str(trace), "TSP_TEST_BIN": str(tools)})
                self.assertEqual(result.returncode, 0, result.stderr)
                text = trace.read_text()
                self.assertNotIn("unexpected-install", text)
                self.assertIn("onboarding.py " + action, text)


if __name__ == "__main__":
    unittest.main()
