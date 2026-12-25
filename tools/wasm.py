"""Compile the core to WebAssembly, into web/public/wasm/: make wasm"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web" / "wasm"
OUT = ROOT / "web" / "public" / "wasm"
EMXX = ROOT / ".emsdk" / "upstream" / "emscripten" / "em++"
EXPORTS = "_field_names,_load_program,_reset,_step,_read_state"


def run(command, **options):
    subprocess.run([str(part) for part in command], check=True, **options)


def build(name, rtl):
    objects = ROOT / "build" / "wasm" / name
    shutil.rmtree(objects, ignore_errors=True)
    objects.mkdir(parents=True)
    package = rtl / "rv32_pkg.sv"
    sources = [WEB / "signals.vlt", package, *sorted(set(rtl.glob("*.sv")) - {package})]
    run(["verilator", "--cc", "-Wall", "--top-module", "core", "--prefix", "Vcore", "--Mdir", objects, *sources])
    root = subprocess.run(["verilator", "--getenv", "VERILATOR_ROOT"], check=True, capture_output=True, text=True)
    include = Path(root.stdout.strip()) / "include"
    env = os.environ | {"EM_CONFIG": str(ROOT / ".emsdk" / ".emscripten")}
    flags = ["-O2", "-I", include, "-I", include / "vltstd", "-I", objects]
    run([EMXX, "-x", "c", *flags, "-c", WEB / "stubs.c", "-o", objects / "stubs.o"], env=env)
    OUT.mkdir(parents=True, exist_ok=True)
    run(
        [
            EMXX, "-std=c++20", "-include", "cstdint", *flags,  # svdpi.h needs it
            WEB / "wrapper.cpp", *sorted(objects.glob("Vcore*.cpp")),
            include / "verilated.cpp", include / "verilated_threads.cpp", objects / "stubs.o",
            "-o", OUT / f"{name}.mjs",
            "-sMODULARIZE", "-sEXPORT_ES6", "-sENVIRONMENT=web,worker,node", "-sALLOW_MEMORY_GROWTH",
            f"-sEXPORTED_FUNCTIONS={EXPORTS}", "-sEXPORTED_RUNTIME_METHODS=HEAPU32,UTF8ToString",
        ],
        env=env,
    )  # fmt: skip
    print(f"{name}: {(OUT / f'{name}.wasm').stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    if not EMXX.exists():
        sys.exit("Emscripten is missing. Run web/setup.sh first.")
    build("clean", ROOT / "rtl")
