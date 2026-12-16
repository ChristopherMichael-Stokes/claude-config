# claude-config

Claude Code user config. `make install` symlinks each entry in `config/` into `~/.claude` and every
`~/.claude-*` profile directory (one per `$CLAUDE_CONFIG_DIR` account), on Linux, macOS and Windows.

## Setup

```sh
make setup     # install the pre-commit hook
make install   # link config/ into every Claude config directory
```

- Windows: turn on Developer Mode (needed for symlinks) and run `setx PYTHONUTF8 1` (needed by
  `make check`). Without make: `uv run sync.py install`.
- Run `make install` again after a new profile's first launch.
- An entry that exists only on the machine is moved into `config/`. One that exists in both is
  backed up to `~/.claude-config-backup/<timestamp>/<config dir>/`, then replaced by the link.

## Commands

```sh
make status        # link state; diffs any link replaced by a regular file
make check         # all pre-commit checks
make test          # hook tests
make audit ARGS="--since 2026-12-01 --until 2026-12-07"  # friction metrics from session transcripts
make update-hooks  # bump pre-commit hook versions older than 7 days
```

## Hooks

- `guard_rm_variable_path.py` denies `rm` arguments like `"$DIR"/*` that would reach a path from `/`
  if the variable were empty.
- `guard_shellcheck_rules.py` denies commands with ShellCheck SC2094 (read and write the same file
  in one pipeline), SC2088 (quoted tilde, except in a `grep`/`rg` argument), SC2146 (ungrouped
  `find -o`) or SC2216 (pipe into `rm`).
- `guard_reply_length.py` sends a reply over 500 words (outside code blocks) back once to be
  shortened.

## Gotchas

- Restart sessions after editing `config/settings.json`. A running session keeps its old copy, and
  a setting changed inside it (e.g. `/effort`) writes that copy back over the repo edits.
- Claude Code rewrites `settings.json` through the link, so diffs can show reordered keys.
- Auto memory is off: all standing instructions live in `config/`.
- Not synced: `~/.claude.json`, credentials, history, projects, plugins and `skills/synced/`.
