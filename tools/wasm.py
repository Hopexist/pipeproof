"""Compile the core, and a copy of it with each bug, to WebAssembly in web/public/wasm/: make wasm"""

import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from site_data import bugs

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web" / "wasm"
BUILD = ROOT / "build" / "wasm"
OUT = ROOT / "web" / "public" / "wasm"
EMSCRIPTEN = ROOT / ".emsdk" / "upstream" / "emscripten"
EXPORTS = "_field_names,_load_program,_reset,_step,_read_state"

NOTICE = """The .wasm and .mjs files on this site are the PipeProof CPU, compiled by Verilator and Emscripten.
They contain code from the projects below, except for the fonts, which are separate files.
Everything else is PipeProof, under the MIT license:
https://github.com/Hopexist/pipeproof/blob/main/LICENSE


==== Verilator runtime (verilated.cpp, verilated_threads.cpp and their headers) ====

Copyright 2003-2026 Wilson Snyder. https://verilator.org
Licensed under LGPL-3.0-only OR Artistic-2.0. Used here, unmodified, under the Artistic License 2.0.
Source: https://github.com/verilator/verilator, as packaged in the OSS CAD Suite release named in
https://github.com/Hopexist/pipeproof/blob/main/setup.sh

"""
# What Emscripten links into the output, from the pinned version itself. Its default allocator,
# dlmalloc, is in the public domain.
LIBRARIES = {
    "Emscripten": "LICENSE",
    "musl": "system/lib/libc/musl/COPYRIGHT",
    "LLVM libc++": "system/lib/libcxx/LICENSE.TXT",
    "LLVM libc++abi": "system/lib/libcxxabi/LICENSE.TXT",
    "LLVM compiler-rt": "system/lib/compiler-rt/LICENSE.TXT",
    "LLVM libc": "system/lib/llvm-libc/LICENSE.TXT",
}


def run(command, **options):
    subprocess.run([str(part) for part in command], check=True, **options)


def emcc(*command):
    run([EMSCRIPTEN / command[0], *command[1:]], env=os.environ | {"EM_CONFIG": str(ROOT / ".emsdk" / ".emscripten")})


def flags(include):
    # svdpi.h needs cstdint
    return ["-std=c++20", "-O2", "-include", "cstdint", "-I", include, "-I", include / "vltstd"]


def build_runtime(include):
    """The parts that every core shares. This also fills Emscripten's cache before the parallel builds."""
    out = BUILD / "runtime"
    out.mkdir(parents=True)
    emcc("emcc", "-O2", "-c", WEB / "stubs.c", "-o", out / "stubs.o")
    for name in ("verilated", "verilated_threads"):
        emcc("em++", *flags(include), "-c", include / f"{name}.cpp", "-o", out / f"{name}.o")


def build(name, patch, include):
    copy = BUILD / name
    shutil.copytree(ROOT / "rtl", copy / "rtl")
    if patch:
        run(["patch", "-p1", "--fuzz=0", "-i", patch], cwd=copy, stdout=subprocess.DEVNULL)
    package = copy / "rtl" / "rv32_pkg.sv"
    sources = [WEB / "signals.vlt", package, *sorted(set((copy / "rtl").glob("*.sv")) - {package})]
    lint = ["-Wall", "-Wno-fatal"] if patch else ["-Wall"]
    run(["verilator", "--cc", *lint, "--top-module", "core", "--prefix", "Vcore", "--Mdir", copy / "cpp", *sources])
    emcc(
        "em++", *flags(include), "-I", copy / "cpp",
        WEB / "wrapper.cpp", *sorted((copy / "cpp").glob("Vcore*.cpp")), *(BUILD / "runtime").glob("*.o"),
        "-o", OUT / f"{name}.mjs",
        "-sMODULARIZE", "-sEXPORT_ES6", "-sENVIRONMENT=web,worker,node", "-sALLOW_MEMORY_GROWTH",
        f"-sEXPORTED_FUNCTIONS={EXPORTS}", "-sEXPORTED_RUNTIME_METHODS=HEAPU32,UTF8ToString",
    )  # fmt: skip
    return f"{name}: {(OUT / f'{name}.wasm').stat().st_size / 1024:.0f} KB"


FONTS = {"Archivo": "OFL-archivo.txt", "Martian Mono": "OFL-martianmono.txt"}


def notices():
    parts = [NOTICE, (ROOT / "web" / "licenses" / "Artistic-2.0.txt").read_text(encoding="utf-8")]
    for name, path in FONTS.items():
        parts.append(f"\n\n==== {name}, a font ====\n\n{(ROOT / 'web' / 'licenses' / path).read_text(encoding='utf-8')}")
    for name, path in LIBRARIES.items():
        parts.append(f"\n\n==== {name} ====\n\n{(EMSCRIPTEN / path).read_text(encoding='utf-8')}")
    return "".join(parts)


def main():
    if not (EMSCRIPTEN / "em++").exists():
        sys.exit("Emscripten is missing. Run web/setup.sh first.")
    for folder in (BUILD, OUT):
        shutil.rmtree(folder, ignore_errors=True)
    OUT.mkdir(parents=True)
    root = subprocess.run(["verilator", "--getenv", "VERILATOR_ROOT"], check=True, capture_output=True, text=True)
    include = Path(root.stdout.strip()) / "include"
    build_runtime(include)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        jobs = [("clean", None), *((bug["id"], bug["path"]) for bug in bugs())]
        for line in pool.map(lambda job: build(*job, include), jobs):
            print(line, flush=True)
    (OUT.parent / "licenses.txt").write_text(notices(), encoding="utf-8")


if __name__ == "__main__":
    main()
