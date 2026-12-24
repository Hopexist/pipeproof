#!/usr/bin/env bash
# Builds the official rv32ui programs, and our directed programs with GNU as, into build/official/.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

COMMIT=d11abcf43810c3f3abcb3e033d4b7de165cd07e7
PREFIX=${RISCV_PREFIX:-riscv64-unknown-elf-}
if ! command -v "${PREFIX}gcc" >/dev/null; then
  echo "Missing ${PREFIX}gcc. Ubuntu: sudo apt-get install -y gcc-riscv64-unknown-elf" >&2
  exit 1
fi

out=build/official
src=$out/riscv-tests
rm -rf "$out"
mkdir -p "$src" "$out/rv32ui" "$out/directed"
git -C "$src" init -q
git -C "$src" fetch -q --depth 1 https://github.com/riscv-software-src/riscv-tests.git "$COMMIT"
git -C "$src" checkout -q FETCH_HEAD

build() { # source, output prefix
  "${PREFIX}gcc" -march=rv32i -mabi=ilp32 -nostdlib -nostartfiles -static -mno-relax \
    -Wl,--build-id=none -Wl,--no-warn-rwx-segments -Wl,-e,0 -T programs/link.ld \
    -I programs/rv32ui_env -I "$src/isa/macros/scalar" -o "$2.elf" "$1"
  "${PREFIX}objcopy" -O binary -j .text "$2.elf" "$2.text"
  "${PREFIX}objcopy" -O binary -j .data "$2.elf" "$2.data"
}

for program in "$src"/isa/rv32ui/*.S; do
  name=$(basename "$program" .S)
  case $name in
    fence_i) ;;  # FENCE.I is the Zifencei extension, which is out of scope
    ma_data) ;;  # expects misaligned accesses to work; this core traps on them
    *) build "$program" "$out/rv32ui/$name" ;;
  esac
done
for program in programs/*.s; do
  build "$program" "$out/directed/$(basename "$program" .s)"
done
