#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
if [[ $(uname -s) != Darwin || $(uname -m) != arm64 ]] || (( $(sw_vers -productVersion | cut -d. -f1) < 13 )); then
    echo "Requires macOS 13 or later on Apple Silicon." >&2
    exit 1
fi
if ! xcode-select -p >/dev/null 2>&1; then
    echo "Run xcode-select --install and finish the installer before running setup." >&2
    exit 1
fi
brew_install() {
    command -v brew >/dev/null || { echo "Install Homebrew or install $* manually." >&2; exit 1; }
    brew install "$@"
}
if ! command -v npm >/dev/null || ! node -e 'process.exit(Number(process.versions.node.split(".")[0]) < 22 ? 1 : 0)'; then
    brew_install node
    export PATH="$(brew --prefix node)/bin:$PATH"
fi
code_cli=$(command -v code || true)
if [[ -z "$code_cli" ]]; then
    code_cli="/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"
    if [[ ! -x "$code_cli" ]]; then
        if [[ -x "$HOME$code_cli" ]]; then code_cli="$HOME$code_cli"; else brew_install --cask visual-studio-code; fi
    fi
fi
bash tools/install/suite.sh
export MAC_HDL_SUITE="$HOME/.local/share/mac-hdl/20261218/oss-cad-suite"
(cd plugin && npm ci --ignore-scripts --no-audit --no-fund)
bash tools/install/package.sh
"$code_cli" --install-extension hbohlin.vhdl-ls --install-extension surfer-project.surfer
"$code_cli" --install-extension "$root/build/mac-hdl.vsix" --force
installed=$("$code_cli" --list-extensions)
for id in atlas976.mac-hdl hbohlin.vhdl-ls surfer-project.surfer; do
    grep -Fxiq "$id" <<< "$installed" || { echo "Missing extension: $id" >&2; exit 1; }
done
python3 -m unittest discover -s tests -v
echo "Open examples/vhdl or examples/systemverilog in VS Code. Reload existing windows."
