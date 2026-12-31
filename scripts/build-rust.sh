#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p dist
rustc --edition=2021 -C opt-level=3 --test tools/calibrate.rs -o dist/retro64_calibrate_tests
dist/retro64_calibrate_tests
rustc --edition=2021 -C opt-level=3 tools/calibrate.rs -o dist/retro64-calibrate
