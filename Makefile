BLOCKS := alu regfile imm_gen decoder branch_unit load_store_unit hazard_unit
JOBS := $(shell getconf _NPROCESSORS_ONLN)

.PHONY: lint lint-core unit unit-tools directed $(BLOCKS:%=lint-%) $(BLOCKS:%=unit-%)
.PHONY: test official rv32ui cov clean regress bugs formal wasm web replay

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

directed:
	pytest -q tb/test_core.py -k "not rv32ui"

test:
	rm -rf $(filter-out build/official,$(wildcard build/*))
	$(MAKE) -k -j$(JOBS) unit-tools $(BLOCKS:%=unit-%) directed

# Needs a RISC-V GCC. Checks the model and the assembler against official programs and tools.
official:
	tools/build_official.sh
	pytest -q model/check_official.py

# The official programs on the RTL. Run 'make official' first.
rv32ui:
	pytest -q tb/test_core.py -k rv32ui

cov:
	PYTHONPATH=.:tb:tools python tools/merge_coverage.py

clean:
	rm -rf build reports

regress replay:
	@echo "'make $@' arrives in Phase 4 (see PLAN.md)" >&2; exit 1

bugs formal:
	@echo "'make $@' arrives in Phase 5 (see PLAN.md)" >&2; exit 1

wasm web:
	@echo "'make $@' arrives in Phase 6 (see PLAN.md)" >&2; exit 1
