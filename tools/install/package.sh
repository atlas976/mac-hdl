#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
root=$PWD
mkdir -p build
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp plugin/package.json plugin/.vscodeignore README.md "$stage/"
mkdir -p "$stage/src" "$stage/resources" "$stage/tools"
cp plugin/src/*.js "$stage/src/"
cp plugin/resources/chip.svg plugin/resources/settings.html "$stage/resources/"
cp tools/hdl tools/artifacts.py tools/diagnostics.py "$stage/tools/"
for dir in simulation analysis synthesis; do
    mkdir "$stage/tools/$dir"
    cp tools/"$dir"/*.py "$stage/tools/$dir/"
done
cp tools/simulation/simulation.cpp "$stage/tools/simulation/"
cd "$stage"
"$root/plugin/node_modules/.bin/vsce" package --no-dependencies \
    --skip-license --out "$root/build/mac-hdl.vsix"
