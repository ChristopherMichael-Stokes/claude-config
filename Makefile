.PHONY: setup install status audit check test update-hooks

setup:
	uvx prek install

install:
	uv run sync.py install

status:
	uv run sync.py status

audit:
	uv run audit.py $(ARGS)

check:
	uvx prek run --all-files

# pins match the hooks' PEP 723 blocks and the ty entry in prek.toml
test:
	uv run --with pytest --with pydantic==2.14.4 --with tree-sitter==0.26.1 \
		--with tree-sitter-bash==0.25.1 --with shellcheck-py==0.11.0.1 pytest tests -q

update-hooks:
	uvx prek update --cooldown-days 7
