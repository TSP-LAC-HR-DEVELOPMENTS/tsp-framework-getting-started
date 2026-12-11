# TSP Framework setup kit 0.1.2

Download the ZIP from the TSP getting-started guide and extract it first. You do not need Git, Python, Claude or Codex to download the kit.

- **Windows:** open `Start-Windows.cmd`. It first reports the effective PowerShell policy, the script's signature and its Internet download mark, and stops with a specific recovery instruction when blocked. The pilot's `setup-windows.ps1` is unsigned. The launcher never changes policy, removes a download mark or trusts a certificate automatically. To run only this read-only check, open a terminal in the extracted folder and use `.\Start-Windows.cmd --diagnose`.
- **macOS:** open `Start-macOS.command`. Alternatively open Terminal, type `bash `, drag `setup-macos.sh` onto Terminal, and press Enter. Missing tools are installed using an existing Homebrew installation. If Homebrew is absent, ask IT to provision it from https://brew.sh or use the manual guide. The kit never installs Homebrew or disables macOS protections.

Choose **1. Set up my computer**, **2. Check my setup**, or **3. Create/open my project**. Rerun the same launcher to resume. Do not run it as administrator unless your IT team requires that for an official installer.

## Windows: unsigned downloaded script

Under **RemoteSigned**, a downloaded, unsigned `.ps1` is blocked by its Internet mark. Review the script from the official TSP download. If your IT policy permits this file, right-click the extracted `setup-windows.ps1` → Properties → Unblock → Apply, then reopen `Start-Windows.cmd`. Unblocking the ZIP after extraction does not necessarily unblock an already extracted script.

Alternatively, in PowerShell opened **in the extracted kit folder**, unblock only this reviewed file:

```powershell
Unblock-File -LiteralPath .\setup-windows.ps1
```

Under **AllSigned**, every script must have a trusted digital signature, even after unblocking. TSP/IT must review and sign the exact script with an approved code-signing certificate, or provision the tools directly. This unsigned public pilot does not meet AllSigned on its own. Under **Restricted**, IT must provide an approved deployment method or script policy. The launcher does not bypass either policy.

Read-only policy inspection in PowerShell: `Get-ExecutionPolicy -List`. IT can run `setup-windows.ps1 -Mode Setup`, `Check` or `Project` after resolving the applicable policy/signature requirements. See [Microsoft execution policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies?view=powershell-5.1) and [Unblock-File](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/unblock-file?view=powershell-5.1).

## Windows: VS Code opens but code is not recognized / extensions cannot be listed

Download kit 0.1.2 or newer, extract it into a fresh folder, and use that folder's launcher. Existing tools do not need to be reinstalled. The helper checks standard locations, the registered installation, and an already running custom copy of VS Code without changing the user's global PATH. It reads the executable and active CLI file from the installed `code.cmd`, supporting both classic and versioned resources layouts.

If VS Code is in a custom/portable folder, open that installed editor before rerunning setup. If its active CLI files are missing, complete its update or repair the installation. Errors now distinguish discovery/layout failures, timeouts and exit codes instead of assuming an extension policy problem. Raw captured subprocess errors are not included in readiness reports. Extension installation output/prompts remain visible in the user's console.

The Windows launcher returns to its menu after an action succeeds, fails or is cancelled. Choose 4 to exit. Direct IT invocations with `-Mode Setup`, `Check` or `Project` still execute one action and return its result.

## What setup does

It detects existing tools; installs missing Git, GitHub CLI, Python 3.13 (minimum supported: 3.11), and VS Code using WinGet/Homebrew; installs the Microsoft Python and OpenAI Codex extensions; optionally installs ABAP FS; asks before saving missing Git identity defaults; and guides GitHub browser sign-in. It asks before setting GitHub's HTTPS credential helper. Existing Git identity defaults are preserved. No global Python packages are installed.

You complete MFA/SSO, organization invitations, Codex sign-in, installer/license prompts, and access approvals yourself. No passwords or tokens are requested by this kit. Authentication is handled by GitHub and its CLI; use the OS credential store according to IT policy. The kit does not inspect Codex credential files or claim that an installed extension proves a working subscription.

## What Check my setup verifies

Python/Git/VS Code/GitHub CLI availability, Python and Codex extensions, Git commit identity, the current GitHub account, active TSP organization membership, and template reads through Git. With `--repository`, it separately checks the project's private visibility, GitHub-reported write permission, and Git reads. It never tests access by pushing. Branch protection and actual push results remain separate.

The checks do not install anything, alter authentication or connect to SAP. A local JSON report is written under `~/TSP-Onboarding/` (your user folder on Windows). You can select it in step 04 of the guide; the browser reads it locally without uploading it. Reports include check results, a GitHub username and an optional repository name, never tokens, passwords or SAP addresses. Treat them as internal information. A report is an observation from one time, not a guarantee of future access. Codex sign-in and permission settings always require human confirmation.

Optional terminal usage:

```text
python onboarding.py check --repository TSP-LAC-HR-DEVELOPMENTS/CLIENT_ID_Name --project /path/to/project --abap
```

On macOS use `python3`. Exit code 0 means the automated checks passed; 1 means action is needed. Manual checks are never automatically marked passed.

## Create/open my project

Existing projects require a private repository and write access. New projects collect Client, Solution ID and short name; preview the exact organization/name, private visibility and local folder; and ask for `CREATE` before creating from the official template. Creation is pinned to the published v0.12.1 main baseline (`d89033ecb33d906ca9bfcdf567b517145686b123`); if main changes, TSP must review/update the kit. It never changes an existing project's framework version.

The utility clones the repository or verifies an existing folder's origin. It asks before trusting project requirements, creates a local `.venv`, installs that project's `requirements.txt`, and opens a local VS Code workspace selecting its Python interpreter. The workspace/report stay outside the repository; `.venv` is excluded locally through Git's `info/exclude`. Existing project settings, source, state, approvals and remotes are not rewritten. On a failed install, fix access and rerun Open existing; do not delete the repository. If a clone left an incomplete folder, ask IT to inspect it or choose another parent folder.

The workspace sets `.venv` as the default interpreter. If VS Code retains a previously selected interpreter, use Command Palette → Python: Select Interpreter → this project's `.venv`. A default cannot override an existing Python extension selection; the utility does not edit the extension's private storage.

The utility never starts framework tasks, grants trust, approves gates, commits, pushes, connects to SAP, starts MCP, activates objects or transports anything. A user allows the project's reviewed VS Code tasks when opening it. Local preparation is independent from lifecycle approval.

## ABAP

ABAP FS installation is optional and grants no SAP permission. Follow the guide's ABAP connection step with Basis and the Technical Lead: authorized DEV/QA system, ADT endpoint, client, credentials in the extension's secure store, and separately configured AI tools. Do not enable SAP/MCP access merely because setup succeeded. Source-only access, data restrictions and write permissions follow project policy. Use a synthetic local ABAP export to try the framework before SAP access is available.

## Pilot validation

CI checks Python behavior on Windows/macOS/Linux, parses PowerShell on Windows, checks Bash syntax on macOS, and validates packaging/site behavior. Native Windows tests extract the real download and reproduce RemoteSigned with an Internet-marked unsigned fixture, verify file-scoped unblock recovery, and check AllSigned, Restricted and diagnostic-only behavior. Policy tests execute only a disposable script fixture. A separate native integration test downloads the official Microsoft VS Code ZIP, uses isolated user/extension directories, installs and lists a data-only VSIX without executable code, checks the real CLI in a versioned layout, and verifies menu recovery. Tool installation, authentication and remote mutations remain mocked. A real clean-laptop install with the team's IT controls and a live authorized DEV/QA connection must still be piloted before a broad rollout. A successful CI run does not claim SAP or tenant acceptance.
