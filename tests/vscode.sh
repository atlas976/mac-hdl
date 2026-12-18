#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
mkdir "$temp/design" "$temp/extensions"
touch "$temp/design/.mac-hdl-test"
cp examples/vhdl/*.{vhd,sv,json} "$temp/design/"
cp examples/systemverilog/counter.sv "$temp/design/"
cp -R "$HOME"/.vscode/extensions/surfer-project.surfer-* "$temp/extensions/"
extension="$PWD/plugin"
if [[ "${1:-}" == "--package" ]]; then
    unzip -q build/mac-hdl.vsix -d "$temp/package"
    extension="$temp/package/extension"
fi
code --user-data-dir "$temp/profile" --extensions-dir "$temp/extensions" \
    --extensionDevelopmentPath="$extension" --extensionTestsPath="$PWD/tests/extension.js" \
    --disable-workspace-trust --skip-welcome --wait "$temp/design"
if [[ ! -f "$temp/design/.passed" ]]; then
    cat "$temp/design/.error" || true
    tail -10 "$temp/design/build/run.log" || true
    grep -h -E 'Error|failed|mac-hdl' "$temp"/profile/logs/*/window*/exthost/exthost.log | tail -20 || true
    echo "VS Code test did not reach its last assertion" >&2
    exit 1
fi
echo "VS Code integration passed"
