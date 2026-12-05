# GAUNTLET v1.1 - single-machine WSL2/Docker build.
# All targets run through uv (https://docs.astral.sh/uv/). `uv sync --extra dev` once.

SEED ?= 42
TASK ?= demo-000

.PHONY: setup demo regauntlet selftest verify lint clean console pack

setup:
	uv sync --extra dev

demo:
	uv run gauntlet demo --seed $(SEED)

# Offline replay of a certified task's trial: re-verify SHA-256 manifest + all gate verdicts.
# (Full container re-execution lands with S2/S4 on build days 3-6; manifest+gate replay works today.)
regauntlet:
	uv run gauntlet regauntlet --task $(TASK)

# CI planted-defect self-test: the pipeline MUST reject seeded defective candidates on every run.
selftest:
	uv run pytest tests/ -q

verify:
	uv run python verify_claims.py

lint:
	uv run ruff check gauntlet/ tests/ verify_claims.py

clean:
	rm -rf .pytest_cache .ruff_cache runs/*.tmp

console:
	uv run gauntlet console

pack:
	uv run python scripts/build_pack.py
