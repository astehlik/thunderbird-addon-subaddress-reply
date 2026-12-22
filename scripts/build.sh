#!/usr/bin/env bash
# Builds dist/subaddress-reply-<version>.xpi and prints its path.
set -euo pipefail
shopt -s nullglob

cd "$(dirname "${BASH_SOURCE[0]}")/.."

version="$(python3 -c 'import json; print(json.load(open("manifest.json"))["version"])')"
target="dist/subaddress-reply-$version.xpi"

mkdir -p dist
rm -f "$target"
python3 -m zipfile --create "$target" manifest.json ./*.html ./*.js ./*.css _locales images
echo "$target"
