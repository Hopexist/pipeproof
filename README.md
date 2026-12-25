# PipeProof

A pipelined RISC-V CPU, a testbench that checks every instruction it finishes,
and a website where you can plant a bug in the CPU and watch the tests catch it.

**Live site: <https://hopexist.github.io/pipeproof/>**

![The site plants a bug in the CPU: a stall is missing in cycle 12, and the tests catch the wrong value in cycle 15](docs/bug_hunt.gif)

| Coverage | Hit | Total | Percent |
|---|---|---|---|
| Lines | 98 | 98 | 100.0% |
| Branches | 108 | 108 | 100.0% |
| Functional bins | 332 | 332 | 100.0% |
| Functional bins, random programs alone | 325 | 332 | 97.89% |
| Expressions, reported without a gate | 192 | 192 | 100.0% |
| Toggles, reported without a gate | 4696 | 5150 | 91.18% |

From `reports/coverage.json` of [this CI run](https://github.com/Hopexist/pipeproof/actions/runs/51718605714), commit c1ba068:
the block tests, the directed programs and 20 random programs.

The site runs the real SystemVerilog, compiled to WebAssembly, in your browser.
There is no JavaScript imitation of the CPU.

## Results

| Check | Result | Recorded in |
|---|---|---|
| Listed bugs | 12 of 12 caught, 12 by random programs alone | [bugs/after_fix.txt](bugs/after_fix.txt), commit 9182519 |
| Blind bugs | 7 of 10 by the whole-core tests on the first run | [bugs/blind/first_run.txt](bugs/blind/first_run.txt), commit ea71166 |
| Blind bugs, after the fixes | 10 of 10 by the whole-core tests | [bugs/blind/after_fix.txt](bugs/blind/after_fix.txt), commit 9182519 |
| Second round | 10 of 10 by the whole-core tests on the first run | [bugs/fresh/ci_run.txt](bugs/fresh/ci_run.txt), commit 15773d4 |
| Random programs | 500 seeds, 0 failed | [CI run](https://github.com/Hopexist/pipeproof/actions/runs/51715745187), commit 9182519 |
| Coverage | 100% of lines and branches, 332 of 332 functional bins | the same run |
| Formal | both proofs pass, and each of the 6 listed bugs in those two modules breaks one | the same run |

The blind bugs were written from the RTL and the RISC-V specification alone, and
committed before the tests ran on them. The original whole-core tests missed three of
them: X01, X04 and X06. The block tests, which check one module at a time, caught all
three ([output](bugs/blind/block_tests.txt)). The whole-core tests were then broadened,
and now catch them as well.

The second round is 10 new bugs, planted after that broadening. Another AI session
wrote them after seeing the RTL and the earlier bug lists, but not the testbench code.
Random programs alone caught 8 of the 10. The run matches the one that came with the
bugs ([first_run.txt](bugs/fresh/first_run.txt)) in everything but its running time.

Coverage changes a little with every commit. The [Results](https://hopexist.github.io/pipeproof/#results)
page always shows the numbers of the deployed commit, taken from its own reports.

## What it shows

The CPU is a 5-stage RV32I core with forwarding, a load-use stall and branches
resolved in EX. The point of the project is the evidence around it:

- **Every retired instruction is compared** with a separate model written from the
  RISC-V specification, together with the exact cycle it should finish in.
- **The model itself is checked** against the official `rv32ui` programs, so the
  CPU and the model cannot simply share one misunderstanding.
- **The tests are tested.** Bugs are planted in copies of the CPU, and a bug counts
  as caught only if a comparison or an assertion fails.
- **The website is checked too.** CI compares the WebAssembly core with the native
  simulation, value by value, and corrupts one value on purpose to show that the
  comparison can fail.

## What is not proven

- **The formal proofs cover only the ALU and the hazard unit.** Everything else is
  tested, not proven: the decoder, immediates, branches, loads and stores, the
  register file, traps, and the pipeline as a whole.
- Full coverage means that every line and every listed situation was exercised. It
  does not mean that no bug is left. The blind test shows this: coverage was already
  complete when the whole-core tests missed three bugs.
- There are no CSRs, interrupts, caches or compressed instructions, and memory always
  answers in one cycle. The core has never run on an FPGA or a chip.

## Run it

You need Linux, macOS on Apple silicon, or Windows through WSL2. To install nothing on
your own machine, open the repo in GitHub Codespaces.

```bash
./setup.sh               # pinned tools, into .tools/ and .venv/ in this folder
source env.sh
make lint test cov       # block tests, directed programs, 20 random programs, coverage
make formal              # the two proofs, and the bugs that must break them
```

The download is several hundred megabytes. With a RISC-V GCC installed you can also run:

```bash
make official            # build the official rv32ui programs
make regress             # everything, with 500 random programs
make bugs                # plant the 12 listed bugs; CATALOGUE=bugs/blind or bugs/fresh for the others
```

If a random program fails, the output shows its seed, and `make replay SEED=n` runs it
again with waveforms. For the website you also need Node 20.19 or newer:

```bash
web/setup.sh             # pinned Emscripten, into .emsdk/
make wasm                # the CPU and 15 copies with a bug, as WebAssembly
make web                 # exports the data and starts a local server
```

[PLAN.md](PLAN.md) describes the design, the phases and their status.

## License

[MIT](LICENSE). The compiled files on the site also contain parts of Verilator and
Emscripten, whose [licenses](https://hopexist.github.io/pipeproof/licenses.txt) are
published with them. The official test programs are downloaded from
[riscv-tests](https://github.com/riscv-software-src/riscv-tests) and are not part of
this repository.
