#!/bin/bash
set -euo pipefail

version=20261218
base="$HOME/.local/share/mac-hdl"
target="$base/$version/oss-cad-suite"
digest=01807c29470ffd25c53478cc0465a7e6a691ee6ab2619cbfd8704bd8883d28a4
url="https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2026-12-18/oss-cad-suite-darwin-arm64-$version.tgz"

if [[ ! -d "$target" ]]; then
    mkdir -p "$base/$version"
    temp=$(mktemp -d "$base/.download.XXXXXX")
    trap 'rm -rf "$temp"' EXIT
    archive=${MAC_HDL_ARCHIVE:-"$temp/suite.tgz"}
    if [[ -z "${MAC_HDL_ARCHIVE:-}" ]]; then
        curl --fail --location --retry 3 --proto '=https' "$url" -o "$archive"
    fi
    actual=$(shasum -a 256 "$archive" | awk '{print $1}')
    [[ "$actual" == "$digest" ]] || { echo "OSS CAD Suite checksum mismatch" >&2; exit 1; }
    tar -xzf "$archive" -C "$temp"
    mv "$temp/oss-cad-suite" "$target"
fi
for tool in ghdl verilator yosys dot; do
    [[ -x "$target/bin/$tool" ]] || { echo "Missing $target/bin/$tool" >&2; exit 1; }
done
echo "OSS CAD Suite: $target"
