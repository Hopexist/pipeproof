#!/usr/bin/env bash
# Installs the pinned Emscripten into .emsdk/. Only 'make wasm' needs it. Safe to rerun.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

EMSCRIPTEN=7.0.5
EMSDK_COMMIT=5ae2b4675db7bf3f066f9b2c74f6e45837e2c0dd

if [ "$(git -C .emsdk rev-parse HEAD 2>/dev/null)" != "$EMSDK_COMMIT" ] || [ ! -x .emsdk/upstream/emscripten/em++ ]; then
  rm -rf .emsdk
  mkdir .emsdk
  git -C .emsdk init -q
  git -C .emsdk fetch -q --depth 1 https://github.com/emscripten-core/emsdk.git "$EMSDK_COMMIT"
  git -C .emsdk checkout -q FETCH_HEAD
  .emsdk/emsdk install "$EMSCRIPTEN"
  .emsdk/emsdk activate "$EMSCRIPTEN"
fi
