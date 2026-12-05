.PHONY: setup install status audit check update-hooks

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

update-hooks:
	uvx prek update --cooldown-days 7
