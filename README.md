# TSP SAP Framework — Getting Started

[Open the guide](https://tsp-lac-hr-developments.github.io/tsp-framework-getting-started/)

**Published template: [v0.12.1](https://github.com/TSP-LAC-HR-DEVELOPMENTS/tsp-sap-development-template/releases/tag/v0.12.1), for internal TSP use.**
Official template: [tsp-sap-development-template](https://github.com/TSP-LAC-HR-DEVELOPMENTS/tsp-sap-development-template).
Template baseline: `d89033ecb33d906ca9bfcdf567b517145686b123`. Framework publication does not approve customer deliverables or live SAP access.

The guide takes an ABAP or SAP integration consultant from an unconfigured computer to their first Framework project. Short, plain-English instructions suit Spanish and Portuguese speakers.

Three tabs separate **Get ready** (one-time computer setup), **New project** (each solution), and **Help** (ABAP connections, glossary and troubleshooting). Each tab shows only its own steps on desktop and mobile. Existing section links open the corresponding tab; URL hashes support reload and browser Back/Forward. Arrow keys, Home and End navigate the tab bar. Without JavaScript, all instructions remain readable as one document.

- **Prepare once:** download/extract the setup kit, run the Windows/macOS launcher, install missing tools/extensions, and complete GitHub and Codex sign-in.
- **Check:** real workstation/GitHub probes produce a local report; the guide displays it locally. Personal Codex confirmations and SAP connection readiness stay separate. Ticking boxes never declares a computer verified.
- **Prepare each solution:** create/open a private repository, verify access/origin, install its `requirements.txt` in a local `.venv`, and open VS Code with that interpreter.
- **Work:** say `Start a new project.` and follow the Framework. v0.12.1 updates the README and pushes scoped work at main milestones in Standard and FastDelivery.
- **ABAP:** separate Basis/Technical Lead connection steps cover ADT, ABAP FS and AI-tool access. The kit never connects to SAP or starts MCP.

## Setup kit · pilot 0.1.2

[Download](https://tsp-lac-hr-developments.github.io/tsp-framework-getting-started/downloads/tsp-framework-setup.zip?v=0.1.2) · [Instructions and behavior](onboarding/README.md) · [Source](onboarding/)

Windows uses WinGet and now checks PowerShell policy/signature/download marking before starting the unsigned pilot script. It reports separate recovery actions for RemoteSigned, AllSigned and Restricted; it never unblocks a file or changes policy automatically. Native Windows regression tests reproduce the Internet-marked unsigned-script failure. macOS uses an existing Homebrew installation. Company policy may require IT to provision tools or sign scripts. The kit never changes execution policy, installs Homebrew, silently replaces Git identity, reads AI credential files, self-approves decisions, or upgrades an existing project's framework. Human authentication, access approval and review of installer prompts remain explicit.

The Windows helper locates VS Code without requiring `code` on the user's PATH and reads the active CLI paths from the installed `code.cmd`, including versioned update directories. Extension installs show their output/prompts. An interrupted or failed action returns to the Windows menu; option 4 exits.

CI checks behavior on Windows, macOS and Linux, native PowerShell syntax, Bash syntax, DOM behavior and the reproducible download. Native Windows integration downloads the official VS Code ZIP, tests version/list/install using isolated profiles and a data-only VSIX, checks versioned resources with the real executable, and drives the packaged menu through failure/cancellation. Install/authentication/network mutations are mocked. **A real clean-laptop pilot with the team's IT settings remains required before broad rollout.** No CI result claims live SAP acceptance.

## Build and verify

```sh
npm ci --ignore-scripts
npm test
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 tools/build_site.py
python3 -m http.server 8080 --bind 127.0.0.1 --directory _site
```

Open http://127.0.0.1:8080. Serve `_site`, rather than the source root, to include the generated ZIP/checksum. Windows: use `python` instead of `python3`. Tests use Node.js 22+ and Python 3.11+; end users do not need Node.js. `jsdom` is a development-only dependency; the page has no runtime dependencies or remote assets.

## Publish

`.github/workflows/checks.yml` runs tests on all three desktop platforms and uploads a pilot site artifact. `.github/workflows/pages.yml` verifies behavior, builds `_site` with the ZIP/checksum, and publishes on pushes to `main`. Settings → Pages → Source must be GitHub Actions.

The site and setup scripts are public. Keep client-specific systems/configuration, proprietary framework runtime, credentials and employee data out of this repository. Reports are read with the browser File API and are not uploaded or persisted by the page. Personal confirmations and OS choice alone use browser local storage; they are not project state.

When the official template changes, review its release, update the baseline constants and version references together, then rerun checks and the clean-laptop pilot as appropriate. The project wizard stops if template main differs from its reviewed baseline; it does not silently adopt a new runtime.
