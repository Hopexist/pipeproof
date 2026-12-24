BLOCKS := alu regfile imm_gen decoder branch_unit load_store_unit hazard_unit
JOBS := $(shell getconf _NPROCESSORS_ONLN)

.PHONY: lint unit unit-tools $(BLOCKS:%=lint-%) $(BLOCKS:%=unit-%)
.PHONY: test official cov clean regress bugs formal wasm web replay

lint: $(BLOCKS:%=lint-%)

$(BLOCKS:%=lint-%): lint-%:
	verilator --lint-only --assert -Wall --top-module $* rtl/rv32_pkg.sv rtl/$*.sv

# One pytest process per block, so the builds run side by side.
unit:
	rm -rf build
	$(MAKE) -k -j$(JOBS) unit-tools $(BLOCKS:%=unit-%)

unit-tools:
	pytest -q tools model tb/lib

$(BLOCKS:%=unit-%): unit-%:
	pytest -q "tb/test_blocks.py::test_block[$*]"

test: unit

# Needs a RISC-V GCC. Checks the model and the assembler against official programs and tools.
official:
	tools/build_official.sh
	pytest -q model/check_official.py

cov:
	python tools/merge_coverage.py

clean:
	rm -rf build reports

regress replay:
	@echo "'make $@' arrives in Phase 4 (see PLAN.md)" >&2; exit 1

bugs formal:
	@echo "'make $@' arrives in Phase 5 (see PLAN.md)" >&2; exit 1

wasm web:
	@echo "'make $@' arrives in Phase 6 (see PLAN.md)" >&2; exit 1
