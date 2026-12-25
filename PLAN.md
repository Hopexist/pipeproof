# PipeProof: project plan

**One line:** a pipelined RISC-V CPU, a testbench that proves it works, and a website where anyone can plant a bug in the CPU and watch the testbench catch it.

## Status

| Phase | What you get | Status |
|---|---|---|
| 0 | Toolchain, CI, one passing test with coverage | done |
| 1 | Verified building blocks | done |
| 2 | Golden model and assembler | done |
| 3 | Working pipelined CPU with a scoreboard | done |
| 4 | Random testing and coverage closure | done. The nightly run passed when started by hand on `main` (seeds 3000-3499); it has not run on its schedule yet |
| 5 | Bug injection and formal | done: 12 of 12 listed bugs caught, 12 by random tests alone; both proofs pass. Blind test: 7 of 10 by the whole-core tests on the first run, 10 of 10 after broadening them. The three they missed (X01, X04, X06) were caught by the block tests. Second round: 10 of 10 new bugs by the whole-core tests on the first run, 8 by random tests alone |
| 6 | Website running the real RTL, plain styling | done: live at <https://hopexist.github.io/pipeproof/>. On the live site at commit 89cfe34, all 34 bundled programs match the native traces and all 15 bugs are caught. Every deployment repeats that check |
| 7 | UI/UX pass with Claude Code plugins | done: live at <https://hopexist.github.io/pipeproof/>. The site test, keyboard, contrast and Lighthouse checks pass on the live site at commit df570ec, in Edge only. Not tested in Firefox, Safari or on a phone |

## Scope

**In:** the RV32I base integer instructions, 5 stages, full forwarding, load-use stall, branches resolved in EX and predicted not taken.

**Simplified:** `FENCE` is a no-op. `ECALL`, `EBREAK`, illegal instructions and misaligned accesses retire with `trap=1` and halt the core. Separate instruction and data memories, one-cycle access.

**Out:** CSRs, interrupts, privilege modes, M/A/F/C extensions, caches, branch prediction. Those are stretch goals at most.

## Architecture

```
 IF ──► ID ──► EX ──► MEM ──► WB ──► retire port
  ▲      │      ▲ ▲     │      │          │
  │      │      │ └─────┘      │          ▼
  │      │      └──────────────┘     scoreboard ◄── golden model
  │      └── load-use stall               │
  └───────── branch/jump flush            ▼
                                   pass/fail + coverage
```

**Expected timing** (these become assertions):

| Event | Cost |
|---|---|
| ALU result used by the next instruction | 0 cycles, forwarded |
| Load used by the next instruction | 1 stall |
| Taken branch, `JAL`, `JALR` | 2 flushed slots |
| Not-taken branch | 0 |

**Retire port.** One record per completed instruction: `valid, order, insn, pc, next_pc, rd_addr, rd_wdata, mem_addr, mem_rmask, mem_wmask, mem_rdata, mem_wdata, trap`. Follow the RISC-V Formal Interface (RVFI) meanings so `riscv-formal` can attach later. When nothing is written, `rd_addr` and `rd_wdata` are 0.

## Phases

### Phase 0: Toolchain and CI

- `setup.sh`: download a **pinned** OSS CAD Suite release into `.tools/`, create `.venv/`, install pinned `cocotb`, `cocotb-coverage`, `pytest`. Check for `g++` and `make`; if missing, print the install command.
- `env.sh`, `Makefile`, `.gitignore`, `README.md`, `.devcontainer/` for Codespaces.
- GitHub Actions running `make lint test`, with `.tools/` cached.
- A 2-operation toy ALU with one cocotb test and a coverage report.

**Exit:** a fresh clone passes with `./setup.sh && source env.sh && make test cov`. CI is green. A deliberately failing SystemVerilog assertion *and* a deliberately failing Python check each turn CI red (then remove both).

### Phase 1: Building blocks

`alu.sv`, `regfile.sv`, `imm_gen.sv`, `decoder.sv`, `branch_unit.sv`, `load_store_unit.sv`, `hazard_unit.sv`.

- ALU: every operation, with corner operands (0, 1, -1, max, min, shift amounts 0 and 31) crossed, plus random.
- Register file: x0 always reads 0; reading a register in the cycle it is written returns the new value.
- Load/store: every width at every legal byte offset, signed and unsigned.
- Decoder: every legal encoding, plus random 32-bit words that must flag illegal correctly.

**Exit:** 100% line and branch coverage on each block, or a written waiver. Zero lint warnings.

### Phase 2: Golden model and assembler

- `model/rv32i.py`: single-step, no pipeline, yields the same record as the retire port. Written from the spec, not from the RTL.
- `tools/asm.py`: labels and the common pseudo-instructions (`li`, `mv`, `j`, `nop`, `ret`, `beqz`).
- **Independent check.** The model, assembler and RTL share one author, so they could share one misunderstanding. Build the official `rv32ui` programs from `riscv-tests` with a RISC-V GCC in CI. The stock test environment uses CSRs, which this core lacks, so supply a small replacement `riscv_test.h` that reports pass/fail through a register and `ECALL`. Skip `fence_i` and `ma_data`, and document why.

**Exit:** the model passes every included `rv32ui` program. The assembler's output matches GNU `as` on all directed programs.

### Phase 3: The pipeline

Build in this order, with tests passing at each step:

1. Straight-line code with `nop`s between dependent instructions
2. Forwarding from EX/MEM and MEM/WB
3. Load-use stall
4. Branch and jump flush
5. Traps and halt

The scoreboard compares every retire record as it happens. On a mismatch it prints the cycle, both records, the last 8 instructions and a disassembly.

**Assertions:** an invalid slot has no side effects; a stall holds the PC and IF/ID; a flushed instruction never retires; retire order rises by exactly 1; every row of the timing table above holds.

**Exit:** all directed programs and all included `rv32ui` programs pass on the RTL. Measured CPI on three hand-counted programs matches the hand count exactly.

### Phase 4: Random testing and coverage closure

**Generator.** Uniformly random instructions almost never create hazards, so bias it: choose registers from a pool of about 5, keep loads close to their users, keep addresses inside data memory, and bound every loop so programs finish.

**Functional coverage** (what the code coverage tool cannot see):

| Group | Bins |
|---|---|
| Instruction | every RV32I instruction retired |
| Dependency | producer {alu, load, upper-imm, link} × distance {1, 2, 3} × operand {rs1, rs2, both} × consumer {alu, load, store, branch, jalr} |
| Forwarding source | each operand mux × {regfile, EX/MEM, MEM/WB}, and both sources matching at once |
| Control | each branch type × {taken, not taken} × {forward, backward} |
| Interaction | load-use stall feeding a branch; branch in a flushed slot; store right after a load to the same address |
| Data | sign and zero corners for each ALU operation; each load width × offset × sign bit |

Measure dependency distance in *retired* instructions, and forwarding source inside the pipeline. They are not the same: after a jump the flushed slots separate a `JAL` from its target, so some combinations are impossible. List those as excluded, with the reason.

**Targets**

| Metric | Gate |
|---|---|
| Line | 100% after waivers |
| Branch | 100% after waivers |
| Functional bins | 100% of non-excluded bins |
| Toggle | reported, not gated |

The line and branch gates were first proposed as 98% and 95%, and raised to 100% once the real numbers were in. `make cov` fails below any gate. Nothing is waived so far. The bins, and the excluded combinations with their reasons, are in `tb/lib/coverage.py`.

`make cov` merges every run and writes `reports/coverage.json` plus annotated source. Close gaps by improving the generator first, then with directed tests, and waive last.

**Exit:** gates met; 500 seeds pass; CI runs a new random seed range nightly and posts the failing seed if one breaks.

### Phase 5: Bug injection and formal

High coverage shows that code ran, not that a mistake would be noticed. This phase measures that.

| ID | Planted bug |
|---|---|
| B01 | Forwards a value "written" to x0 |
| B02 | MEM/WB forwarding missing |
| B03 | Older value wins when both forwarding sources match |
| B04 | Load-use stall ignores rs2 |
| B05 | `SRA` shifts in zeros |
| B06 | Taken branch flushes one slot instead of two |
| B07 | `BLTU` compares as signed |
| B08 | `LB` zero-extends |
| B09 | `SLTIU` immediate is zero-extended before comparing |
| B10 | `JALR` leaves bit 0 of the target set |
| B11 | Store data is not forwarded |
| B12 | Register file misses a same-cycle write and read |

Each is a patch in `bugs/`, applied to a scratch copy. `make bugs` records which test caught it, on which cycle, and how many random programs it took.

**Formal:** use SymbiYosys to prove the ALU against a simple reference and prove the hazard unit's forwarding and stall choices for all inputs.

**Exit:** 12 of 12 bugs caught, with **at least 8 caught by random tests alone**. A surviving bug is a testbench gap: fix the testbench, then rerun. Both proofs pass.

### Phase 6: Website, functional version

`make wasm` compiles the clean core, each of the 12 listed bug variants, and X01, X04 and X06: the three blind bugs that the original whole-core tests missed and the block tests caught. Variants load only when picked. A small C++ wrapper exposes `reset`, `load_program`, `step` and `read_state`.

Four views in one workbench:

1. **Pipeline.** Step or play a program. See which instruction is in each stage, and stalls, flushes and forwarding paths as they fire.
2. **Waveforms.** A canvas viewer sharing one time cursor with the pipeline.
3. **Coverage.** Annotated RTL source, and the dependency group as a heatmap. Click a cell to see a program that hit it.
4. **Bug hunt.** Pick a bug, press run, and see the first retired instruction that disagrees with the golden model, expected against actual.

The golden traces are exported from the Python model for a fixed set of programs, so the site never needs a second model in JavaScript.

**Exit:** deployed to GitHub Pages by CI. For every bundled program, the WASM core's retire trace equals the native simulation's trace. All 15 bugs are detected in the browser. Every number shown comes from `reports/` or the recorded tables in `bugs/`, with the commit it came from.

### Phase 7: UI/UX with Claude Code plugins

Install inside Claude Code:

```
/plugin install frontend-design@claude-plugins-official
/plugin install playwright@claude-plugins-official
/reload-plugins
```

- **frontend-design** sets the visual direction and builds the interface.
- **playwright** lets Claude open the real site, click through it, take screenshots and fix what it sees.

Paste this prompt:

> Use the frontend-design skill to redesign the site in `web/`. The audience is a hardware engineer or recruiter who gives it 60 seconds. The first screen should be the live CPU, already running, with one clear action: "Break this CPU". That starts the bug hunt and ends on the exact instruction where the testbench caught the bug.
>
> Before writing code, propose two different visual directions with palette, type and layout, and let me choose. Draw from the world of logic analyzers, die photos and timing diagrams. Avoid the default dark-dashboard-with-neon look, gradient text and grids of identical cards.
>
> Design rules: one shared time cursor across pipeline, waveform and instruction list. Give stall, flush and forward each its own color *and* shape so they work without color vision. Use a monospaced font with tabular figures for hex values and signals. Motion should only show data moving between stages, and must respect `prefers-reduced-motion`.
>
> Keep all simulation logic and data unchanged. Then use Playwright to check the site at 375, 768 and 1440 px wide, in light and dark themes, by keyboard only. Look at the screenshots, fix what is wrong, and repeat until there is nothing left to fix. Show me before and after.

**Keyboard:** Space plays and pauses, arrow keys step, `R` resets, `B` opens the bug hunt.

**Exit**

- A first-time visitor can reach a caught bug in 2 clicks or fewer
- No horizontal page scroll at 375 px; wide content scrolls inside its own panel
- Every control is reachable by keyboard with a visible focus ring; text contrast meets WCAG AA
- Lighthouse: Performance ≥ 90, Accessibility ≥ 95
- No console errors, and the Phase 6 trace checks still pass
- README opens with a short GIF of the bug hunt, the coverage table and the live link

## Risks

| Risk | Plan |
|---|---|
| Model and RTL share the same misunderstanding | Official `rv32ui` tests, and formal on the ALU |
| Coverage stalls near the end | Bias the generator before writing directed tests |
| The site drifts from the real core | CI compares WASM and native traces on every push |
| CI gets slow | 20 seeds per push, 500 nightly, cached tools |
| Tool updates break the build | Every version pinned in `setup.sh` |

## Toolchain check

Tried on Ubuntu 24.04 on 24 Dec 2026 with a small registered ALU, not the full CPU:

| Step | Result |
|---|---|
| OSS CAD Suite 2026-12-20 (Verilator 5.055 dev) + cocotb 2.1.0 + Python 3.13 | 500 random operations passed |
| `verilator_coverage` report | Worked, and flagged the one untested `case` branch |
| SymbiYosys with z3 | A small counter proof passed |
| Verilator C++ to WebAssembly (Emscripten 3.1.6, run in Node) | Correct results, 68 KB gzipped, 1 million cycles in about 0.1 s |

The bundle is about a 690 MB download and 2.2 GB unpacked. The full CPU will build more slowly and run more slowly than these figures. The WebAssembly build was first tried in an actual browser at the start of Phase 6, and works.

**Platform:** Linux, macOS, or Windows through WSL2. To install nothing at all, open the repo in GitHub Codespaces.

## Stretch goals

1. `riscv-formal` on the full core through the retire port
2. Random memory wait states, which stress the stall logic
3. M extension with a multi-cycle divider
4. An editor on the site for your own assembly programs
