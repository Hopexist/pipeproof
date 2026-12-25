#!/usr/bin/env bash
# Installs the RISC-V GCC on a CI machine. A download that stalls is stopped and tried again.
# The versions are fixed because this file is part of the cache key of the programs they build.
set -uo pipefail

for try in 1 2 3 4; do
  if sudo timeout -k 5 "${TRY_SECONDS:-100}" bash -c '
    dpkg --configure -a &&
    apt-get update -o Acquire::Retries=3 -o Acquire::http::Timeout=15 &&
    apt-get install -y --no-install-recommends -o Acquire::Retries=3 -o Acquire::http::Timeout=15 \
      gcc-riscv64-unknown-elf=13.2.0-11ubuntu1+12 binutils-riscv64-unknown-elf=2.42-1ubuntu1+6'; then
    exit 0
  fi
  echo "::warning::Installing the RISC-V GCC failed or stalled, try $try of 4"
done
exit 1
