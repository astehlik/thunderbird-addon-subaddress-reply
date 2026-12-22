#!/usr/bin/env bash
# Prints the subjects of all commits since the last release that changed files of the add-on, one paragraph each.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

last_tag="$(git describe --tags --abbrev=0 --match "v*")"
git log --no-merges --reverse --invert-grep --grep="^Raise version to " --format="%s%n" "$last_tag..HEAD" -- \
    manifest.json ":(glob)*.html" ":(glob)*.js" ":(glob)*.css" _locales images
