#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
if [[ "${1:-}" == "--native" ]]; then
    shift
    exec python3 scripts/build.py "$@"
fi
command -v docker >/dev/null || { echo "Docker ausente. Instale Docker ou use bash build.sh --native." >&2; exit 1; }
network=()
if [[ " $* " != *" --offline "* ]]; then
    docker build --platform linux/amd64 -f docker/Dockerfile -t retro64-build:0.1.1 .
else
    docker image inspect retro64-build:0.1.1 >/dev/null
    network=(--network none)
fi
docker run --rm "${network[@]}" --platform linux/amd64 --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$PWD:/project" retro64-build:0.1.1 python3 scripts/build.py "$@"
