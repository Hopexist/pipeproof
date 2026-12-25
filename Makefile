BLOCKS := alu regfile imm_gen decoder branch_unit load_store_unit hazard_unit
JOBS := $(shell getconf _NPROCESSORS_ONLN)

# Random programs: seeds FIRST_SEED to FIRST_SEED + SEEDS - 1.
SEEDS = 20
FIRST_SEED = 1
export SEEDS FIRST_SEED

.PHONY: lint lint-core unit unit-tools core-tests $(BLOCKS:%=lint-%) $(BLOCKS:%=unit-%)
.PHONY: test official check-official rv32ui cov clean regress bugs formal wasm site-data web replay

lint: $(BLOCKS:%=lint-%) lint-core

$(BLOCKS:%=lint-%): lint-%:
	verilator --lint-only --assert -Wall --top-module $* rtl/rv32_pkg.sv rtl/$*.sv

lint-core:
	verilator --lint-only --assert -Wall --top-module core -y rtl rtl/rv32_pkg.sv rtl/core.sv tb/core_sva.sv

# One pytest process per block, so the builds run side by side.
unit:
	$(MAKE) -k -j$(JOBS) unit-tools $(BLOCKS:%=unit-%)

unit-tools:
	pytest -q tools model tb/lib

$(BLOCKS:%=unit-%): unit-%:
	pytest -q "tb/test_blocks.py::test_block[$*]"

# Everything that runs on the core shares one build. RV32UI=1 adds the official programs.
core-tests:
	pytest -q tb/test_core.py $(if $(RV32UI),,-k "not rv32ui")

test:
	rm -rf $(filter-out build/official,$(wildcard build/*))
	$(MAKE) -k -j$(JOBS) unit-tools $(BLOCKS:%=unit-%) core-tests

# Needs a RISC-V GCC. Checks the model and the assembler against official programs and tools.
official:
	tools/build_official.sh
	$(MAKE) check-official

# The same checks on programs that are already in build/official/.
check-official:
	pytest -q model/check_official.py

# The official programs on the RTL. Run 'make official' first.
rv32ui:
	pytest -q tb/test_core.py -k rv32ui

cov:
	PYTHONPATH=.:tb:tools python tools/merge_coverage.py

clean:
	rm -rf build reports

# Everything, with 500 seeds. Run 'make official' first.
regress: SEEDS = 500
regress:
	$(MAKE) test RV32UI=1 SEEDS=$(SEEDS)

replay:
	PIPEPROOF_SEED=$(or $(SEED),$(error usage: make replay SEED=n)) pytest -q -rP tb/test_replay.py

# Plant each bug in bugs/, or in CATALOGUE, and require a test to notice. Run 'make official' first.
CATALOGUE = bugs
bugs: SEEDS = 500
bugs:
	PYTHONPATH=.:tb:tools python tools/bugs.py $(CATALOGUE)

formal:
	python tools/formal.py

# Needs Emscripten: run web/setup.sh first.
wasm:
	PYTHONPATH=.:tools python tools/wasm.py

# Run 'make test cov formal' first, or unpack the 'reports' artifact of a CI run here.
site-data:
	PYTHONPATH=.:tools python tools/site_data.py

web: site-data
	cd web && npm ci && npm run dev
