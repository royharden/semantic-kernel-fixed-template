#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if (( $# != 1 )); then
    printf '%s\n' 'Usage: bash provision.sh /path/to/pinned/semantic-kernel' >&2
    exit 2
fi
upstream=$1
pin=4bb64ee3abcab6d007e1ea04e8fe5c2eb7c41267
if [[ "$(git --no-optional-locks -C "$upstream" rev-parse HEAD)" != "$pin" ]]; then
    printf 'Semantic Kernel checkout must be at %s\n' "$pin" >&2
    exit 2
fi
if [[ -n "$(git --no-optional-locks -C "$upstream" status --porcelain=v1)" ]]; then
    printf '%s\n' 'Use a clean Semantic Kernel checkout.' >&2
    exit 2
fi

mkdir -p .sandbox
build=$(mktemp -d "$PWD/.sandbox/provision-XXXXXXXX")
trap 'rm -rf -- "$build"' EXIT
mkdir "$build/source" "$build/home"
export HOME="$build/home" USERPROFILE="$build/home"
export XDG_CONFIG_HOME="$HOME" XDG_CACHE_HOME="$HOME/cache"
export PIP_CONFIG_FILE=/dev/null PIP_DISABLE_PIP_VERSION_CHECK=1
git --no-optional-locks -C "$upstream" archive "$pin" -- \
    python/semantic_kernel python/pyproject.toml python/README.md python/LICENSE |
    tar -x -C "$build/source" --strip-components=1
if [[ -e .source || -L .source ]]; then
    if [[ -L .source || ! -d .source ]] || ! diff -qr -- "$build/source" .source; then
        printf '%s\n' 'The existing .source differs from the pinned Python tree.' >&2
        exit 2
    fi
else
    mv -- "$build/source" .source
fi

python3 -m venv .venv
.venv/bin/python -m pip --isolated install --index-url https://pypi.org/simple ./.source pytest
