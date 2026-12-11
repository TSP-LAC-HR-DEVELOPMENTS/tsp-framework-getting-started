"""Exercise the packaged helper with real VS Code, isolated profiles and a data-only VSIX."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "_site/downloads/tsp-framework-setup.zip"
VSCODE_URL = "https://update.code.visualstudio.com/latest/win32-x64-archive/stable"
FIXTURE_ID = "tsp-onboarding-test.empty-extension"


def fixture_vsix(destination):
    manifest = {"name": "empty-extension", "publisher": "tsp-onboarding-test", "version": "0.0.1",
                "displayName": "Empty onboarding test fixture", "engines": {"vscode": "^1.70.0"},
                "description": "Data-only CI fixture. No main, activation events, commands or executable code.",
                "categories": ["Other"]}
    with zipfile.ZipFile(destination, "w") as archive:
        archive.writestr("extension/package.json", json.dumps(manifest))
        archive.writestr("extension.vsixmanifest", '''<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
<Metadata><Identity Language="en-US" Id="empty-extension" Version="0.0.1" Publisher="tsp-onboarding-test"/>
<DisplayName>Empty onboarding test fixture</DisplayName><Description xml:space="preserve">Data-only test fixture</Description>
<Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="^1.70.0"/></Properties></Metadata>
<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation><Dependencies/>
<Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/></Assets>
</PackageManifest>''')
        archive.writestr("[Content_Types].xml", '''<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="json" ContentType="application/json"/><Default Extension="vsixmanifest" ContentType="text/xml"/></Types>''')


def main():
    if sys.platform != "win32":
        raise RuntimeError("Run this integration test on Windows.")
    with tempfile.TemporaryDirectory(prefix="TSP O'Brien & Code ") as temporary:
        base = Path(temporary).resolve()
        kit_dir = base / "kit"
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(kit_dir)
        kit_dir /= "tsp-framework-setup"
        spec = importlib.util.spec_from_file_location("packaged_onboarding", kit_dir / "onboarding.py")
        kit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(kit)
        download = base / "vscode.zip"
        print("Downloading official VS Code stable ZIP for isolated CLI verification.", flush=True)
        with urllib.request.urlopen(VSCODE_URL, timeout=120) as response, download.open("wb") as output:
            shutil.copyfileobj(response, output)
        install = base / "Programs/Microsoft VS Code"
        with zipfile.ZipFile(download) as archive:
            archive.extractall(install)
        launcher = install / "bin/code.cmd"
        assert launcher.is_file(), "Official VS Code ZIP has no Windows CLI launcher."
        user_data = base / "Profile O'Brien & %TSP_UNEXPANDED%"
        extensions = base / "Extensions O'Brien & %TSP_UNEXPANDED%"
        flags = ["--user-data-dir", str(user_data), "--extensions-dir", str(extensions)]
        with patch.dict(os.environ, {"LOCALAPPDATA": str(base), "VSCODE_DEV": "1"}), \
             patch.object(kit.shutil, "which", return_value=None):
            assert Path(kit.executable("code")) == launcher, "VS Code should be found even without code on PATH."
            status, version = kit.code_command([*flags, "--version"], timeout=90)
            assert status == 0 and re.search(r"(?m)^\d+\.\d+", version), version
            print("PASS: real VS Code version through packaged helper, without code on PATH.", flush=True)
            status, listed = kit.code_command([*flags, "--list-extensions"], timeout=90)
            assert status == 0, listed
            vsix = base / "empty-extension.vsix"
            fixture_vsix(vsix)
            status, detail = kit.code_command([*flags, "--install-extension", str(vsix)], timeout=120)
            assert status == 0, detail
            status, listed = kit.code_command([*flags, "--list-extensions"], timeout=90)
            assert status == 0 and FIXTURE_ID in listed.lower().splitlines(), listed
            assert any(path.name.startswith(FIXTURE_ID) for path in extensions.iterdir()), "Arguments were not retained literally."
            print("PASS: install/list a data-only VSIX with literal spaces, apostrophes, ampersands and percent signs.", flush=True)
            native, cli, *_ = kit.windows_code_entrypoint(launcher)
            if cli.relative_to(install).parts[0] == "resources":
                version_root = install / "04c0d99f4f"
                version_root.mkdir()
                shutil.move(str(install / "resources"), version_root / "resources")
                launcher.write_text('@echo off\nsetlocal\nset VSCODE_DEV=\nset ELECTRON_RUN_AS_NODE=1\n"%~dp0..\\Code.exe" "%~dp0..\\04c0d99f4f\\resources\\app\\out\\cli.js" %*\nendlocal\n')
            status, listed = kit.code_command([*flags, "--list-extensions"], timeout=90)
            assert status == 0 and FIXTURE_ID in listed.lower().splitlines(), listed
            print("PASS: real VS Code also works with a versioned resources directory selected by code.cmd.", flush=True)

        # Drive the actual PowerShell menu; replace only the temporary Python action.
        (kit_dir / "onboarding.py").write_text("import sys\nprint('EXPECTED_FIXTURE_FAILURE')\nsys.exit(1)\n")
        environment = {**os.environ, "PSExecutionPolicyPreference": "RemoteSigned", "TSP_NO_PAUSE": "1"}
        for inputs, expect_failure in (("2\n4\n", True), ("1\nNO\n4\n", False)):
            result = subprocess.run(["powershell.exe", "-NoLogo", "-NoProfile", "-File", str(kit_dir / "setup-windows.ps1")],
                                    input=inputs, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=60, env=environment)
            assert result.returncode == 0, result.stdout
            assert result.stdout.count("1. Set up my computer") >= 2, result.stdout
            assert ("EXPECTED_FIXTURE_FAILURE" in result.stdout) == expect_failure, result.stdout
        print("PASS: the packaged Windows menu returns after failure/cancellation and exits only on option 4.", flush=True)


if __name__ == "__main__":
    main()
