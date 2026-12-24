RTL := $(wildcard rtl/*.sv)

.PHONY: lint unit test cov clean regress bugs formal wasm web replay

lint:
	verilator --lint-only --assert -Wall $(RTL)

unit:
	rm -rf build
	pytest -ra tb tools

test: unit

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
