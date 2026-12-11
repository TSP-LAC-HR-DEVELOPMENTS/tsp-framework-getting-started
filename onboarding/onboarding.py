#!/usr/bin/env python3
"""TSP workstation onboarding. Standard library only; never reads AI credentials."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone

VERSION = "0.1.2"
ORG = "TSP-LAC-HR-DEVELOPMENTS"
TEMPLATE = f"{ORG}/tsp-sap-development-template"
TEMPLATE_VERSION = "v0.12.1"
TEMPLATE_SHA = "d89033ecb33d906ca9bfcdf567b517145686b123"
EXTENSIONS = {"python_extension": "ms-python.python", "codex_extension": "openai.chatgpt"}
ABAP_EXTENSION = "murbani.vscode-abap-remote-fs"
IDENTIFIER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9_-])?\Z")
LOCAL = Path.home() / "TSP-Onboarding"


class OnboardingError(Exception):
    pass


def run(args, *, cwd=None, interactive=False, timeout=45, env=None, failure_detail=False):
    """No shell interpolation. Never include subprocess output in error reports."""
    child_env = os.environ.copy()
    child_env.update({"GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"})
    if interactive:
        child_env.pop("GH_PROMPT_DISABLED", None)
        child_env.pop("GIT_TERMINAL_PROMPT", None)
    if env:
        child_env.update(env)
    try:
        result = subprocess.run(
            [str(a) for a in args], cwd=cwd, env=child_env,
            stdout=None if interactive else subprocess.PIPE,
            stderr=None if interactive else subprocess.DEVNULL,
            text=True, timeout=None if interactive else timeout, check=False,
        )
        if result.returncode and failure_detail:
            return result.returncode, f"The command returned exit code {result.returncode}."
        return result.returncode, (result.stdout or "").strip()
    except subprocess.TimeoutExpired:
        return 1, f"The command did not finish within {timeout} seconds." if failure_detail else ""
    except OSError as error:
        if failure_detail:
            number = getattr(error, "winerror", None) or error.errno
            return 1, f"Windows could not start the command (error {number})." if sys.platform == "win32" else f"The command could not start (error {number})."
        return 1, ""


def executable(name):
    # Windows also ships an extensionless POSIX `code` script. Select the CMD CLI.
    found = (shutil.which("code.cmd") if name == "code" and sys.platform == "win32" else None) or shutil.which(name)
    if found:
        return found
    candidates = []
    if name == "code":
        if sys.platform == "win32":
            candidates = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Microsoft VS Code/bin/code.cmd",
                           Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Microsoft VS Code/bin/code.cmd",
                           Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft VS Code/bin/code.cmd"]
        else:
            candidates = [Path("/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"),
                          Path.home() / "Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"]
    available = next((str(p) for p in candidates if p.is_file()), None)
    if available or name != "code" or sys.platform != "win32":
        return available
    # App Paths supports a custom install without changing the user's PATH.
    try:
        import winreg
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
                try:
                    with winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\App Paths\Code.exe", 0, winreg.KEY_READ | view) as key:
                        value = winreg.QueryValueEx(key, "")[0]
                        if not isinstance(value, str):
                            continue
                        native = Path(os.path.expandvars(value.strip('"')))
                    candidate = native.parent / "bin/code.cmd"
                    if candidate.is_file():
                        return str(candidate)
                except OSError:
                    continue
    except ImportError:
        pass
    # A running custom/portable copy can be located read-only. Never inspect argv.
    status, paths = run(["powershell.exe", "-NoLogo", "-NoProfile", "-Command",
                         "Get-Process -Name Code -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Path -Unique"], timeout=15)
    if not status:
        for value in paths.splitlines():
            native = Path(value.strip())
            candidate = native.parent / "bin/code.cmd"
            if native.name.lower() == "code.exe" and candidate.is_file():
                return str(candidate)
    return None


def windows_code_entrypoint(code):
    """Read the active paths from Microsoft's launcher; never evaluate batch text."""
    launcher = Path(code).resolve()
    if launcher.suffix.lower() == ".exe":
        launcher = launcher.parent / "bin/code.cmd"
    elif not launcher.suffix:
        launcher = launcher.with_suffix(".cmd")
    if launcher.suffix.lower() not in {".cmd", ".bat"} or not launcher.is_file():
        raise OnboardingError("The Windows VS Code launcher code.cmd was not found. Check where code resolves in CMD.")
    root = launcher.parent.parent.resolve()
    try:
        content = launcher.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        raise OnboardingError("The installed VS Code launcher could not be read.") from None
    # Both classic and versioned updates use quoted %~dp0-relative paths.
    match = re.search(r'^\s*"(%~dp0[^"\r\n]+\.exe)"\s+"(%~dp0[^"\r\n]+cli\.js)"([^\r\n]*)', content, re.I | re.M)
    if not match:
        raise OnboardingError("The installed code.cmd has an unsupported format. Check code --list-extensions in CMD.")
    paths = [(launcher.parent / value[5:].replace("\\", "/")).resolve() for value in match.group(1, 2)]
    native, cli = paths
    if any(not path.is_relative_to(root) for path in paths) or [part.lower() for part in cli.parts[-4:]] != ["resources", "app", "out", "cli.js"]:
        raise OnboardingError("The installed code.cmd does not reference a supported local VS Code CLI.")
    if not native.is_file() or not cli.is_file():
        raise OnboardingError("VS Code's active launcher points to missing files. Finish its update or repair VS Code, then rerun setup.")
    flags = ["--ms-enable-electron-run-as-node"] if "--ms-enable-electron-run-as-node" in match.group(3).split() else []
    return [native, cli, *flags]


def code_command(args, *, timeout=45, interactive=False):
    code = executable("code")
    if not code:
        return 1, "VS Code's command was not found. Install VS Code or reopen the setup kit after installation."
    if sys.platform == "win32":
        try:
            command = windows_code_entrypoint(code)
        except (OnboardingError, OSError) as error:
            return 1, str(error) if isinstance(error, OnboardingError) else "The installed VS Code paths could not be inspected."
        # Use the launcher's exact active version, with native argv and no cmd.exe.
        return run([*command, *args], env={"ELECTRON_RUN_AS_NODE": "1", "VSCODE_DEV": ""}, timeout=timeout, interactive=interactive, failure_detail=True)
    return run([code, *args], timeout=timeout, interactive=interactive, failure_detail=True)


def git(args, **kwargs):
    return run([executable("git") or "git", *args], **kwargs)


def gh(args, **kwargs):
    return run([executable("gh") or "gh", *args], **kwargs)


def github_json(endpoint):
    status, value = gh(["api", "--hostname", "github.com", endpoint])
    if status:
        return None
    try:
        return json.loads(value)
    except ValueError:
        return None


def repository_name(client, solution_id, name):
    client, solution_id = client.strip(), solution_id.strip()
    if not IDENTIFIER.fullmatch(client) or not IDENTIFIER.fullmatch(solution_id):
        raise OnboardingError("Client and Solution ID must use letters, numbers, dots, _ or -. No spaces.")
    description = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    description = re.sub(r"[^A-Za-z0-9]+", "-", description).strip("-")
    result = f"{client}_{solution_id}_{description}"
    if not description or len(result) > 100:
        raise OnboardingError("Provide a short solution name; the full repository name must be at most 100 characters.")
    return result


def validate_repository(value):
    value = value.strip()
    if not value.startswith(ORG + "/") or not IDENTIFIER.fullmatch(value[len(ORG) + 1:]):
        raise OnboardingError(f"Use {ORG}/repository-name, without a URL, spaces or extra path segments.")
    if len(value.split("/")[1]) > 100:
        raise OnboardingError("Repository names must be at most 100 characters.")
    return value


def origin_repository(url):
    for prefix in ("https://github.com/", "git@github.com:", "ssh://git@github.com/"):
        if url.startswith(prefix):
            result = url[len(prefix):]
            return result.removesuffix(".git")
    return None


def check(check_id, label, passed, fix, *, detail="", required=True):
    return {"id": check_id, "label": label, "status": "PASS" if passed else "ACTION_NEEDED",
            "required": required, "detail": detail, "fix": "" if passed else fix}


def diagnose(repository=None, project=None, abap=False):
    """Observational probes only. Does not log in, install, push or contact SAP."""
    items = [check("python", "Python 3.11 or later", sys.version_info >= (3, 11),
                   "Run Set up my computer, or ask IT to install Python 3.11+.",
                   detail=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")]
    for tool, label in (("git", "Git"), ("gh", "GitHub CLI")):
        status, _ = run([executable(tool) or tool, "--version"])
        items.append(check(tool, label, status == 0, f"Run Set up my computer to install {label}."))
    status, detail = code_command(["--version"])
    items.append(check("vscode", "VS Code", status == 0, detail or "Install VS Code, then reopen the setup kit."))
    status, extensions = code_command(["--list-extensions"])
    installed = set(extensions.lower().splitlines()) if status == 0 else set()
    for key, extension in EXTENSIONS.items():
        items.append(check(key, extension, extension in installed, "Run Set up my computer to install the extension."))
    if abap:
        items.append(check("abap_extension", "ABAP FS extension", ABAP_EXTENSION in installed,
                           "Run Set up my computer and choose the ABAP extension."))
    identity_args = ["-C", str(project)] if project else []
    identity_ok = all(git([*identity_args, "config", "--get", key])[1] for key in ("user.name", "user.email"))
    items.append(check("git_identity", "Git commit identity", identity_ok,
                       "Run Set up my computer to enter missing name/email defaults, or configure this project's Git identity."))
    user = github_json("user")
    account = user.get("login", "") if isinstance(user, dict) else ""
    items.append(check("github_auth", "GitHub account", bool(account),
                       "Run Set up my computer and finish browser sign-in.", detail=account))
    membership = github_json(f"user/memberships/orgs/{ORG}") if account else None
    active = isinstance(membership, dict) and membership.get("state") == "active"
    items.append(check("github_org", "TSP organization membership", active,
                       "Accept the TSP organization invitation. If already accepted, ask the administrator about SSO/app authorization."))
    status, refs = git(["-c", "credential.interactive=false", "ls-remote", "--exit-code",
                        f"https://github.com/{TEMPLATE}.git", "HEAD"])
    items.append(check("template_clone", "Template readable through Git", status == 0 and bool(refs),
                       "Check your connection and Git credentials. Run setup to link Git to your GitHub account."))
    if repository:
        repository = validate_repository(repository)
        metadata = github_json(f"repos/{repository}")
        permissions = metadata.get("permissions", {}) if isinstance(metadata, dict) else {}
        items.append(check("repo_write", "Project write permission reported by GitHub", permissions.get("push") is True,
                           "Check the account shown above. Ask the TSP administrator for write access to this project.",
                           detail="No push attempted; branch policies still apply."))
        items.append(check("repo_private", "Project repository is private", isinstance(metadata, dict) and metadata.get("private") is True,
                           "Ask the repository owner to confirm the required private visibility."))
        status, refs = git(["-c", "credential.interactive=false", "ls-remote", "--exit-code",
                            f"https://github.com/{repository}.git", "HEAD"])
        items.append(check("repo_clone", "Project readable through Git", status == 0 and bool(refs),
                           "Run setup to link Git credentials, then ask the administrator about repository access or SSO."))
    if project:
        interpreter = venv_python(Path(project))
        status, _ = run([interpreter, "-c", "import yaml, openpyxl, docx"])
        items.append(check("project_packages", "Project Python environment", status == 0,
                           "Use Create/open my project to prepare this repository's Python environment."))
    manual = [{"id": "codex_login", "label": "Codex sign-in and account access", "status": "NEEDS_CONFIRMATION",
               "detail": "In the project's Codex panel, sign in with the TSP-provided account and send hello. Verify that it answers."},
              {"id": "codex_permissions", "label": "Codex project permissions", "status": "NEEDS_CONFIRMATION",
               "detail": "Use project-limited permissions with approval requests for broader actions. Do not select full access."}]
    if abap:
        manual.append({"id": "sap_connection", "label": "SAP connection and AI tools", "status": "NEEDS_CONFIRMATION",
                       "detail": "Follow the guide's ABAP connection step with Basis and the Technical Lead. This utility has not connected to SAP."})
    return {"schema_version": 1, "tool": "tsp-onboarding", "tool_version": VERSION,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "repository": repository, "checks": items, "manual_checks": manual,
            "automated_checks_passed": all(item["status"] == "PASS" for item in items if item["required"])}


def write_report(report, destination):
    destination = Path(destination).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for item in report["checks"]:
        print(f"[{item['status']}] {item['label']}" + (f": {item['detail']}" if item["detail"] else ""))
        if item["fix"]:
            print(f"  Next: {item['fix']}")
    print("\nAutomated checks passed." if report["automated_checks_passed"] else "\nSome checks need action.")
    print("Codex sign-in/permissions and SAP access are separate human checks.")
    print(f"Local report: {destination}\nYou may open this JSON file in step 04 of the guide. Nothing is uploaded.")


def ask_yes(question, default=False):
    answer = input(question + (" [Y/n] " if default else " [y/N] ")).strip().lower()
    return answer in {"y", "yes"} or (not answer and default)


def setup():
    if not all(executable(tool) for tool in ("git", "gh", "code")):
        raise OnboardingError("First run Start-Windows.cmd or Start-macOS.command and choose Set up my computer.")
    status, listed = code_command(["--list-extensions"])
    if status:
        raise OnboardingError("VS Code could not list extensions. " + (listed or "The CLI did not return a result.") + " Open the installed VS Code and retry from this menu. If it still fails, use its Extensions view and share this exact message with TSP support.")
    extensions = dict(EXTENSIONS)
    if ask_yes("Will you work with ABAP? Install ABAP FS (no SAP connection is made)?"):
        extensions["abap_extension"] = ABAP_EXTENSION
    installed = set(listed.lower().splitlines())
    for extension in extensions.values():
        if extension not in installed:
            print(f"Installing VS Code extension: {extension}")
            status, detail = code_command(["--install-extension", extension], timeout=300, interactive=True)
            if status:
                raise OnboardingError(f"Could not install {extension}. {detail} Review the installer output above, then retry from the menu.")
    for key, label in (("user.name", "Your name for Git commits"), ("user.email", "Your TSP email for Git commits")):
        if not git(["config", "--global", "--get", key])[1]:
            value = input(f"{label} (Enter to skip): ").strip()
            if value and ask_yes(f"Save {value!r} as your Git default? Existing defaults are preserved."):
                if git(["config", "--global", key, value])[0]:
                    raise OnboardingError("Git could not save the identity. Ask IT about your Git configuration permissions.")
    user = github_json("user")
    if not isinstance(user, dict) or not user.get("login"):
        print("Finish GitHub sign-in in your browser. Complete MFA/SSO yourself.")
        status, _ = gh(["auth", "login", "--hostname", "github.com", "--web", "--git-protocol", "https"], interactive=True)
        if status:
            raise OnboardingError("GitHub sign-in did not finish. Rerun setup when your account/access is ready.")
        user = github_json("user")
    if not isinstance(user, dict) or not user.get("login"):
        raise OnboardingError("Could not verify the signed-in GitHub account. Check GitHub CLI authentication.")
    print(f"GitHub account: {user['login']}")
    if not ask_yes("Is this the account TSP authorized for your projects?", default=True):
        raise OnboardingError("Run gh auth switch --hostname github.com (or gh auth login for another account), then rerun setup.")
    if ask_yes("Use this GitHub CLI account for GitHub HTTPS Git access? This sets the github.com credential helper."):
        if gh(["auth", "setup-git", "--hostname", "github.com"])[0]:
            raise OnboardingError("Could not configure the GitHub credential helper. Ask IT before changing existing credentials.")
    report = diagnose(abap="abap_extension" in extensions)
    write_report(report, LOCAL / "readiness.json")
    print("\nNext: open VS Code, sign in to Codex with the TSP-provided account, and send hello.")
    return report["automated_checks_passed"]


def venv_python(project):
    return project / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def verify_local_project(project, repository):
    status, top = git(["-C", str(project), "rev-parse", "--show-toplevel"])
    status_origin, origin = git(["-C", str(project), "remote", "get-url", "origin"])
    if status or status_origin or Path(top).resolve() != project.resolve() or origin_repository(origin) != repository:
        raise OnboardingError("The existing folder is not the requested repository. Choose another parent folder; nothing was overwritten.")
    for marker in ("AGENTS.md", ".framework/PROTOCOL.md", "requirements.txt"):
        path = project / marker
        if not path.is_file() or not path.resolve().is_relative_to(project.resolve()):
            raise OnboardingError(f"This repository lacks a local Framework {marker}. Ask the project owner to check its template.")


def prepare_environment(project):
    venv = project / ".venv"
    if venv.is_symlink():
        raise OnboardingError("The project's .venv is a link. Ask the project owner to select a local environment.")
    interpreter = venv_python(project)
    if not venv.exists():
        if run([sys.executable, "-m", "venv", venv], interactive=True)[0]:
            raise OnboardingError("Could not create .venv. Check Python's venv support and folder permissions; rerun to resume.")
    if not interpreter.is_file() or not (venv / "pyvenv.cfg").is_file():
        raise OnboardingError("The existing .venv is incomplete. Ask IT/project owner to repair it, then rerun. It was not deleted.")
    if run([interpreter, "-m", "pip", "install", "-r", project / "requirements.txt"], interactive=True)[0]:
        raise OnboardingError("Project package installation failed. Check your proxy/package access, then rerun; the repository is preserved.")
    if run([interpreter, "-m", "pip", "check"])[0]:
        raise OnboardingError("Python reports incompatible project packages. Ask IT/project owner to review the environment.")
    # Keep the environment local even when an older template lacks a .gitignore rule.
    status, exclude = git(["-C", str(project), "rev-parse", "--git-path", "info/exclude"])
    if not status:
        exclude_file = Path(exclude)
        if not exclude_file.is_absolute():
            exclude_file = project / exclude_file
        existing = exclude_file.read_text(encoding="utf-8") if exclude_file.exists() else ""
        if "/.venv/" not in existing.splitlines():
            exclude_file.parent.mkdir(parents=True, exist_ok=True)
            with exclude_file.open("a", encoding="utf-8") as stream:
                stream.write("\n# Local TSP Python environment\n/.venv/\n")
    return interpreter


def project_flow():
    if not all(executable(tool) for tool in ("git", "gh", "code")):
        raise OnboardingError("First run Set up my computer so Git, GitHub CLI and VS Code are available.")
    print("\n1. Open an existing TSP solution\n2. Create a private solution from the TSP template")
    choice = input("Choose 1 or 2: ").strip()
    if choice not in {"1", "2"}:
        raise OnboardingError("Choose 1 to open an existing repository or 2 to create one.")
    if choice == "2":
        client = input("Client code: ")
        solution_id = input("Solution / Integration ID: ")
        name = input("Short solution name: ")
        repository = f"{ORG}/{repository_name(client, solution_id, name)}"
    else:
        repository = validate_repository(input(f"Repository ({ORG}/name): "))
    default_parent = Path.home() / "Documents/TSP-Projects"
    parent = Path(input(f"Parent folder (Enter for {default_parent}): ").strip() or default_parent).expanduser().resolve()
    project = parent / repository.split("/")[1]
    if choice == "2":
        if project.exists():
            raise OnboardingError("That local folder already exists. Use Open an existing TSP solution to resume.")
        baseline = github_json(f"repos/{TEMPLATE}/commits/main")
        if not isinstance(baseline, dict) or baseline.get("sha") != TEMPLATE_SHA:
            raise OnboardingError("The template baseline changed or could not be verified. Ask TSP to update the setup kit before creating a project.")
        print(f"\nCreate: {repository}\nVisibility: PRIVATE\nTemplate: {TEMPLATE_VERSION}\nLocal folder: {project}")
        if input("Type CREATE to create this repository: ").strip() != "CREATE":
            print("Repository creation cancelled.")
            return
        if gh(["repo", "create", repository, "--private", "--template", TEMPLATE], interactive=True)[0]:
            raise OnboardingError("Repository creation did not complete. Check GitHub before retrying; use Open existing if it was created.")
    metadata = github_json(f"repos/{repository}")
    if not isinstance(metadata, dict) or metadata.get("private") is not True or metadata.get("permissions", {}).get("push") is not True:
        raise OnboardingError("A private repository and write permission are required. Check your GitHub account and ask the TSP administrator.")
    print(f"\nOpen: {repository}\nLocal folder: {project}\nPython environment: .venv (inside the project)")
    if not ask_yes("Prepare this trusted Framework repository, install its requirements, and open it in VS Code?"):
        print("Project preparation cancelled.")
        return
    if not project.exists():
        parent.mkdir(parents=True, exist_ok=True)
        if git(["clone", f"https://github.com/{repository}.git", str(project)], interactive=True)[0]:
            raise OnboardingError("Clone failed. Check GitHub credentials/network and the local folder, then use Open existing to resume.")
    verify_local_project(project, repository)
    interpreter = prepare_environment(project)
    # The workspace is outside Git: no absolute paths or local settings are committed.
    workspace = LOCAL / "workspaces" / (project.name + ".code-workspace")
    workspace.parent.mkdir(parents=True, exist_ok=True)
    workspace.write_text(json.dumps({"folders": [{"path": str(project)}],
                                    "settings": {"python.defaultInterpreterPath": str(interpreter)}}, indent=2) + "\n", encoding="utf-8")
    report_file = LOCAL / (project.name + "-readiness.json")
    write_report(diagnose(repository, project), report_file)
    if code_command(["--new-window", str(workspace)])[0]:
        raise OnboardingError(f"Project prepared. Open this workspace in VS Code manually: {workspace}")
    print("In VS Code, confirm Python: Select Interpreter uses this project's .venv. A previous interpreter selection can override the new default.")
    print('\nNext: in this project\'s Codex panel, sign in and say "Start a new project." For an existing project, ask "What should I do next?"')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("menu", "setup", "check", "project"), nargs="?", default="menu")
    parser.add_argument("--repository", help=f"Check a project: {ORG}/name")
    parser.add_argument("--project", type=Path, help="Local project folder to check")
    parser.add_argument("--abap", action="store_true", help="Also check ABAP FS installation; never connects to SAP")
    parser.add_argument("--output", type=Path, default=LOCAL / "readiness.json")
    args = parser.parse_args(argv)
    try:
        if sys.version_info < (3, 11):
            raise OnboardingError("Python 3.11+ is required. Run the platform setup launcher first.")
        action = args.action
        if action == "menu":
            print(f"TSP Framework setup kit {VERSION}\n1. Set up my computer\n2. Check my setup\n3. Create/open my project\n4. Exit")
            action = {"1": "setup", "2": "check", "3": "project", "4": "exit"}.get(input("Choose 1–4: ").strip())
        if action == "setup":
            return 0 if setup() else 1
        elif action == "check":
            repository = validate_repository(args.repository) if args.repository else None
            if args.project:
                if not repository:
                    raise OnboardingError("Supply --repository with --project so the local origin can be verified.")
                verify_local_project(args.project.resolve(), repository)
            report = diagnose(repository, args.project, args.abap)
            write_report(report, args.output)
            return 0 if report["automated_checks_passed"] else 1
        elif action == "project":
            project_flow()
        elif action != "exit":
            raise OnboardingError("Choose a listed menu option.")
        return 0
    except (OnboardingError, EOFError, KeyboardInterrupt) as error:
        print(f"\nAction needed: {error or 'Cancelled. Rerun the kit when ready.'}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"\nAction needed: a local file operation failed ({error.strerror}). Check folder permissions with IT, then rerun.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
