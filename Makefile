# Counterproof developer/reviewer entry points.
# `make demo` spends nothing; `make live` performs ONE testnet purchase.

PY := .venv/bin/python
CP := .venv/bin/counterproof

.PHONY: help bootstrap check lint type test test-fast review judge-demo demo verify-onchain dry live wallet doctor ledger clean-evidence

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

bootstrap: ## create the pinned dev environment
	uv venv .venv --python 3.12
	uv pip install --python $(PY) -e '.[dev]'
	bash sandbox_assets/provision.sh

check: lint type test ## everything CI runs

lint: ## ruff lint + format check
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .

type: ## mypy (strict)
	.venv/bin/mypy

test: ## full deterministic suite (no network, no money)
	$(PY) -m pytest -ra

test-fast: ## unit tests only
	$(PY) -m pytest tests/unit -q

demo: ## offline end-to-end demo (no network, no money) + independent verification
	./scripts/demo.sh

review: ## build the static read-only judge page from the sealed bundle (writes docs/hackathon/site/)
	$(CP) review
	@echo "open docs/hackathon/site/index.html"

judge-demo: ## ONE judge command: verify frozen evidence, replay both gate outcomes, break a copy (no money)
	./scripts/judge_demo.sh

verify-onchain: ## re-check the sealed settlement claim against public RPCs (read-only, needs network)
	$(PY) -m counterproof.evidence.onchain evidence/coordination/coord-cf847643ea71044b

dry: ## dry run against the LIVE node (unpaid 402 + real signing)
	./scripts/h2_run.sh
live: ## ONE bounded testnet purchase + local verification (needs a funded wallet)
	./scripts/h2_run.sh --live

wallet: ## create/show the H2 testnet wallet and its funding commands
	./scripts/h2_wallet.sh --fund-cmd

doctor: ## environment / profile / ledger / sandbox / reachability check
	$(CP) doctor

ledger: ## durable payment state
	$(CP) ledger

clean-evidence: ## remove regenerable local evidence (keeps committed bundles)
	rm -rf evidence/ledger evidence/target evidence/jobs
