#!/usr/bin/env bash
# Usage: tests/run.sh [thunderbird-version|esr|release...]
# Set ADDON to test another checkout of the add-on or a built .xpi file.
set -euo pipefail

tests_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
addon="$(realpath "${ADDON:-$tests_dir/..}")"

# Thunderbird only recognises packed add-ons by their file extension.
mount=/addon
if [ -f "$addon" ]; then
    mount=/addon.xpi
fi

current_version() {
    curl -fsSL https://product-details.mozilla.org/1.0/thunderbird_versions.json | jq -er ".$1"
}

if [ $# -eq 0 ]; then
    set -- esr
fi

status=0
for version in "$@"; do
    case "$version" in
        esr) version="$(current_version THUNDERBIRD_ESR)" ;;
        release) version="$(current_version LATEST_THUNDERBIRD_VERSION)" ;;
    esac
    echo "=== Thunderbird $version ==="
    image="subaddress-reply-test:$version"
    docker build --quiet --build-arg "THUNDERBIRD_VERSION=$version" --tag "$image" "$tests_dir"
    docker run --rm --init --network none --shm-size 1g \
        --volume "$addon:$mount:ro" \
        --env "ADDON=$mount" \
        --volume "$tests_dir:/tests:ro" \
        "$image" || status=1
done
exit "$status"
