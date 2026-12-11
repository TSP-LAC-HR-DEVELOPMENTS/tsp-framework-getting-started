#!/bin/bash
set -euo pipefail

kit_dir="$(cd "$(dirname "$0")" && pwd)"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
mode="${1:-menu}"

find_python() {
    local candidate
    for candidate in python3.13 python3 /Library/Frameworks/Python.framework/Versions/3.13/bin/python3; do
        if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)' >/dev/null 2>&1; then
            command -v "$candidate"
            return 0
        fi
    done
    return 1
}

has_code() {
    command -v code >/dev/null 2>&1 || test -f '/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code' || test -f "$HOME/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"
}

if [[ "$(uname -s)" != Darwin ]]; then
    printf 'This launcher is for macOS. Use Start-Windows.cmd on Windows.\n' >&2
    exit 1
fi
if [[ "$mode" == menu ]]; then
    printf 'TSP Framework setup kit\n1. Set up my computer\n2. Check my setup\n3. Create/open my project\n4. Exit\n'
    read -r -p 'Choose 1-4: ' choice
    case "$choice" in
        1) mode=setup ;; 2) mode=check ;; 3) mode=project ;; 4) exit 0 ;;
        *) printf 'Choose a listed option.\n' >&2; exit 1 ;;
    esac
fi
case "$mode" in setup|check|project) ;; *) printf 'Use setup, check or project.\n' >&2; exit 1 ;; esac

if [[ "$mode" == setup ]]; then
    printf 'Setup keeps existing installations and installs missing Git, GitHub CLI, Python and VS Code using Homebrew.\n'
    read -r -p 'Continue? Type YES: ' answer
    [[ "$answer" == YES ]] || exit 0
    missing=()
    command -v git >/dev/null 2>&1 && git --version >/dev/null 2>&1 || missing+=(git)
    command -v gh >/dev/null 2>&1 || missing+=(gh)
    find_python >/dev/null || missing+=(python@3.13)
    if (( ${#missing[@]} > 0 )) || ! has_code; then
        if ! command -v brew >/dev/null 2>&1; then
            printf 'Action needed: ask IT to install Homebrew from https://brew.sh, or install the tools using the manual guide, then rerun. This kit does not install Homebrew or change system protections.\n' >&2
            exit 1
        fi
        # macOS ships Bash 3.2: expanding an empty array with nounset is an error.
        if (( ${#missing[@]} > 0 )); then
            for package in "${missing[@]}"; do
                if ! brew install "$package"; then
                    printf 'Installation failed. Ask IT about permissions/proxy restrictions, then rerun setup.\n' >&2
                    exit 1
                fi
            done
        fi
        if ! has_code; then
            brew install --cask visual-studio-code || { printf 'VS Code installation failed. Ask IT, then rerun.\n' >&2; exit 1; }
        fi
    fi
fi
if ! kit_python="$(find_python)"; then
    printf 'Python 3.11+ was not found. Choose Set up my computer, or ask IT to install Python, then reopen the kit.\n' >&2
    exit 1
fi
exec "$kit_python" "$kit_dir/onboarding.py" "$mode"
