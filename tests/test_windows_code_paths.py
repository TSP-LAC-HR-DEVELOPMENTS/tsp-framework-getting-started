"""Windows launcher contracts, including versioned VS Code updates and absent PATH."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("onboarding_code_paths", ROOT / "onboarding/onboarding.py")
kit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kit)


class WindowsCodeTests(unittest.TestCase):
    def fixture(self, root, versioned=False):
        launcher = root / "bin/code.cmd"
        launcher.parent.mkdir(parents=True)
        native = root / "Code.exe"
        native.touch()
        relative = "04c0d99f4f/resources/app/out/cli.js" if versioned else "resources/app/out/cli.js"
        cli = root / relative
        cli.parent.mkdir(parents=True)
        cli.touch()
        reference = relative.replace("/", "\\")
        launcher.write_text(f'@echo off\nset VSCODE_DEV=\nset ELECTRON_RUN_AS_NODE=1\n"%~dp0..\\Code.exe" "%~dp0..\\{reference}" %*\n')
        return launcher, native, cli

    def test_classic_and_active_versioned_paths_come_from_official_launcher(self):
        for versioned in (False, True):
            with self.subTest(versioned=versioned), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "O'Brien & VS Code"
                launcher, native, cli = self.fixture(root, versioned)
                self.assertEqual(kit.windows_code_entrypoint(launcher), [native.resolve(), cli.resolve()])
                self.assertEqual(kit.windows_code_entrypoint(native), [native.resolve(), cli.resolve()])
                self.assertEqual(kit.windows_code_entrypoint(launcher.with_suffix("")), [native.resolve(), cli.resolve()])

    def test_editor_discovery_does_not_require_code_on_path(self):
        with tempfile.TemporaryDirectory() as temp:
            launcher, _, _ = self.fixture(Path(temp) / "Programs/Microsoft VS Code", True)
            with patch.object(kit.sys, "platform", "win32"), patch.object(kit.shutil, "which", return_value=None), \
                 patch.dict(kit.os.environ, {"LOCALAPPDATA": temp}):
                self.assertEqual(Path(kit.executable("code")), launcher)

    def test_no_guessing_old_resources_or_newest_folder_during_updates(self):
        with tempfile.TemporaryDirectory() as temp:
            launcher, native, cli = self.fixture(Path(temp), True)
            cli.unlink()
            old = Path(temp) / "resources/app/out/cli.js"
            old.parent.mkdir(parents=True)
            old.touch()
            with self.assertRaisesRegex(kit.OnboardingError, "active launcher points to missing files"):
                kit.windows_code_entrypoint(launcher)

    def test_unsupported_or_outside_install_paths_are_not_executed(self):
        with tempfile.TemporaryDirectory() as temp:
            launcher, _, _ = self.fixture(Path(temp))
            launcher.write_text('"%~dp0..\\..\\outside.exe" "%~dp0..\\resources\\app\\out\\cli.js" %*\n')
            with self.assertRaises(kit.OnboardingError):
                kit.windows_code_entrypoint(launcher)
            launcher.write_text("@echo off\nunsupported custom wrapper\n")
            with self.assertRaisesRegex(kit.OnboardingError, "unsupported format"):
                kit.windows_code_entrypoint(launcher)

    def test_native_argv_retains_literal_user_paths_and_clears_dev_mode(self):
        with tempfile.TemporaryDirectory() as temp:
            launcher, native, cli = self.fixture(Path(temp), True)
            workspace = str(Path(temp) / "O'Brien & %UNEXPANDED%/project.code-workspace")
            with patch.object(kit.sys, "platform", "win32"), patch.object(kit, "executable", return_value=str(launcher)), \
                 patch.object(kit, "run", return_value=(0, "")) as child:
                kit.code_command(["--new-window", workspace])
            self.assertEqual(child.call_args.args[0], [native.resolve(), cli.resolve(), "--new-window", workspace])
            self.assertEqual(child.call_args.kwargs["env"], {"ELECTRON_RUN_AS_NODE": "1", "VSCODE_DEV": ""})
            self.assertNotIn("shell", child.call_args.kwargs)

    def test_failure_details_do_not_include_raw_output_or_credentials(self):
        completed = subprocess.CompletedProcess(["code"], 7, stdout="synthetic-secret-from-stderr-or-stdout")
        with patch.object(subprocess, "run", return_value=completed):
            status, detail = kit.run(["code", "--list-extensions"], failure_detail=True)
        self.assertEqual(status, 7)
        self.assertIn("7", detail)
        self.assertNotIn("synthetic-secret", detail)
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired(["code"], 45)):
            self.assertIn("45 seconds", kit.run(["code"], failure_detail=True)[1])


if __name__ == "__main__":
    unittest.main()
