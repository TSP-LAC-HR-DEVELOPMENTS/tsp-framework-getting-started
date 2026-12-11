#!/usr/bin/env python3
"""Build the static site and a self-contained, versioned setup download."""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ("index.html", "styles.css", "app.js", "favicon.svg", "TSP Blue - PNG.png", "TSP White - PNG.png")
KIT_FILES = ("Start-Windows.cmd", "setup-windows.ps1", "Start-macOS.command", "setup-macos.sh", "onboarding.py", "README.md")


def build(destination=None):
    destination = Path(destination) if destination else ROOT / "_site"
    destination.mkdir(parents=True, exist_ok=True)
    for name in ASSETS:
        shutil.copyfile(ROOT / name, destination / name)
    (destination / ".nojekyll").touch()
    downloads = destination / "downloads"
    downloads.mkdir(exist_ok=True)
    archive = downloads / "tsp-framework-setup.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as kit:
        for name in KIT_FILES:
            entry = zipfile.ZipInfo("tsp-framework-setup/" + name, date_time=(2026, 12, 11, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (0o100755 if name.endswith((".sh", ".command")) else 0o100644) << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            kit.writestr(entry, (ROOT / "onboarding" / name).read_bytes())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (downloads / "tsp-framework-setup.zip.sha256").write_text(f"{digest}  tsp-framework-setup.zip\n", encoding="ascii")
    print(json.dumps({"site": str(destination), "archive": str(archive), "sha256": digest}))
    return destination


if __name__ == "__main__":
    build()
