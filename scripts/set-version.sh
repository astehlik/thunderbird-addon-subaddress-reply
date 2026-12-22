#!/usr/bin/env bash
# Usage: scripts/set-version.sh <version>
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

version="$1"
current="$(jq -r .version manifest.json)"

if ! [[ "$version" =~ ^(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2}$ ]]; then
    echo "Version must look like 1.2.3, got: $version" >&2
    exit 1
fi
highest="$(printf '%s\n' "$current" "$version" | sort --version-sort | tail -n 1)"
if [ "$version" = "$current" ] || [ "$version" != "$highest" ]; then
    echo "Version $version is not higher than the current version $current" >&2
    exit 1
fi

sed -i -E "s/^( *\"version\": )\"[^\"]*\"/\1\"$version\"/" manifest.json
test "$(jq -r .version manifest.json)" = "$version"
