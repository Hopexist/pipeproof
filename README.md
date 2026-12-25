# PipeProof

A pipelined RISC-V CPU, a testbench that proves it works, and a website where
anyone can plant a bug in the CPU and watch the testbench catch it.

The project is at an early stage. [PLAN.md](PLAN.md) shows the current status.

## Run it

You need Linux, macOS on Apple silicon, or Windows through WSL2. To install
nothing on your own machine, open the repo in GitHub Codespaces.

```bash
./setup.sh
source env.sh
make lint test cov
```

`setup.sh` puts everything in `.tools/` and `.venv/` inside this folder. The
download is several hundred megabytes. `make cov` writes `reports/coverage.json`
and annotated source.

`make regress` runs 500 random programs and the official ones (run `make official`
first; it needs a RISC-V GCC). If a random program fails, `make replay SEED=n` runs
it again and records waveforms.
