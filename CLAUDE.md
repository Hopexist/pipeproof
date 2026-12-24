CLAUDE.md: PipeProof
A 5-stage pipelined RV32I CPU in SystemVerilog, verified with Verilator and cocotb, plus a static website where the real RTL runs in the browser (Verilator C++ compiled to WebAssembly). No FPGA, no backend.
The product is the verification, not the CPU. A reader should be able to see what was tested, how well, and proof that the testbench catches bugs.
`PLAN.md` has the phases, exit criteria and design detail. Read the current phase before starting work. Do not start a later phase until the current one's exit criteria pass.
Commands

```bash
./setup.sh          # project-local tools into .tools/ and .venv/ (no system-wide installs)
source env.sh       # .venv/bin first on PATH, then .tools/oss-cad-suite/bin
make lint           # verilator --lint-only -Wall, zero warnings
make unit           # block-level tests (ALU, regfile, decoder, hazard unit)
make test           # unit + directed CPU programs + 20 random seeds
make regress        # test + rv32ui suite + SEEDS=500 random programs
make cov            # merge coverage, write reports/coverage.json and annotated source
make bugs           # apply each bugs/*.patch to a copy, require a test to fail
make formal         # SymbiYosys on alu and hazard_unit
make wasm           # clean core and each bug variant into web/public/wasm/
make web            # vite dev server
make replay SEED=n  # rerun one random program with waves on
```

If a target does not exist yet, it belongs to a later phase. Say so; do not fake its output.
Layout

```
rtl/        synthesizable SystemVerilog, one module per file
tb/         test_*.py = pytest runners; tb_*.py = cocotb testbenches
tb/lib/     driver, monitor, scoreboard, coverage, program generator
model/      golden RV32I model in pure Python
tools/      assembler, coverage merge, report export
bugs/       one .patch per injected bug, plus catalogue.yaml
formal/     .sby files and harnesses
programs/   directed .s programs
reports/    generated, never hand-edited, gitignored
web/        Vite + TypeScript static site
```

Verification rules

1. The golden model never copies the RTL. Write `model/` from the RISC-V unprivileged spec. Never read `rtl/` to decide what the model should do, and never change the model just to make a test pass.
2. On a mismatch, find out who is wrong first. Cite the spec section, then fix that side. Add a directed test that reproduces the bug before fixing it.
3. Never weaken a check to go green. No deleting asserts, lowering thresholds, widening tolerances, skipping seeds or adding `xfail` without asking me.
4. Every random failure is reproducible. Print the seed and the exact `make replay` command. Use `random.Random(seed)`, never the global `random`.
5. Compare every retired instruction on the retire port: PC, instruction, rd, rd value, memory address, mask and data. Final register state alone hides bugs.
6. Coverage waivers need a reason. Each goes in `tb/waivers.yaml` with file, line and why it is unreachable. "Hard to hit" is not a reason.
7. A test that has never failed proves nothing. For each new checker, break the RTL on purpose once and confirm that it fires.
8. All published numbers come from `reports/`. Never type a coverage figure, test count or CPI into the README or the site.

RTL conventions

* SystemVerilog: `logic`, `always_ff`, `always_comb`, `unique case` with a `default`. No latches, `#` delays or `initial` in `rtl/`.
* Clock `clk`; synchronous active-low reset `rst_n`.
* Pipeline signals carry the stage they belong to: `id_rs1`, `ex_alu_result`, `mem_rd`, `wb_wdata`.
* Every pipeline register has a `valid` bit. An invalid slot must never write registers, write memory, redirect the PC or retire.
* Shared types and opcodes live in `rtl/rv32_pkg.sv`. No magic numbers in the datapath.
* Forwarding, stall and flush logic lives only in `hazard_unit.sv`.
* No bug-injection code in `rtl/`. Bugs are patches.

Toolchain facts

* cocotb is 2.x. Many tutorials show 1.x code that breaks. Use `Clock(sig, 10, unit="ns").start()`, `.value.to_unsigned()` / `.to_signed()`, and `cocotb_tools.runner`. Not `units=`, `BinaryValue`, `.value.integer` or `cocotb.runner`.
* cocotb 2.x needs Verilator 5.036 or newer. Ubuntu 24.04's apt package is 5.020, too old. Use the pinned bundle from `setup.sh`.
* The PyPI `verilator` package simulates but lacks `verilator_coverage_bin`, so it cannot make reports. Do not switch to it.
* Drive inputs on `FallingEdge`, sample just before the next drive. This avoids races.
* `coverage.dat` is written to the runner's `test_dir` and overwritten each run. Give every test and seed its own `test_dir` under `build/`.
* Build with `--coverage --assert -Wall`. Add `--trace --trace-fst --trace-structs` only for replay; tracing is slow.
* Verilator is 2-state, so it will not show X-propagation. Randomize initial values (`--x-initial unique`, `+verilator+rand+reset+2`) to expose missing resets.
* The Yosys SystemVerilog front end supports only part of SVA. In `formal/`, use immediate assertions inside clocked blocks.
* The WASM link needs stubs for `pthread_getaffinity_np`, `pthread_setaffinity_np` and `sched_getcpu`. See `web/wasm/stubs.c`.

Web rules

* Static files only, deployed to GitHub Pages. No server, accounts or analytics.
* The site runs the compiled RTL. Never write a JavaScript imitation of the CPU.
* WASM runs in a Web Worker so the page never freezes.
* Until Phase 7 the UI is plain and functional. Do not spend time on styling before then.

Workflow

* Work on a branch per phase. Small commits, each passing `make lint test`.
* End a phase by running its exit criteria and pasting the real output. If something fails, report it as failing.
* Update the status table in `PLAN.md` at the end of each phase.
* Ask before adding a dependency, changing the ISA scope or changing the retire-port signals.
