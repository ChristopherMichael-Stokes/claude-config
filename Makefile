.PHONY: setup build eval install status audit check test update-hooks

PROVIDER ?= all

setup:
	uvx prek install

build install status:
	uv run sync.py $@ --provider $(PROVIDER)

audit:
	uv run audit.py --provider $(PROVIDER) $(ARGS)

eval: build
	uv run --with pytest python -m pytest tests/test_providers.py -q

check:
	uvx prek run --all-files

# pins match the hooks' PEP 723 blocks and the ty entry in prek.toml
test:
	uv run --with pytest --with pydantic==2.14.4 --with tree-sitter==0.26.1 \
		--with tree-sitter-bash==0.25.1 --with shellcheck-py==0.11.0.1 python -m pytest tests -q

update-hooks:
	uvx prek update --cooldown-days 7
