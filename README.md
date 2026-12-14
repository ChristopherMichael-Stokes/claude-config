# claude-config

Claude Code user config, symlinked into `~/.claude` and every `~/.claude-*` profile directory
Claude Code has created (one per `$CLAUDE_CONFIG_DIR` account) on Linux, macOS and Windows.

```sh
make setup     # install the prek git hook
make install   # link config/ entries into place; Windows without make: uv run sync.py install
make status    # show link state, diff any link replaced by a regular file
make check     # all pre-commit checks via uvx prek
make audit     # usage measurements from session transcripts; ARGS="--since 2026-12-01 --until 2026-12-07"
make update-hooks  # bump hook revs older than 7 days
```

- Windows needs Developer Mode (or an elevated shell) for the symlinks, Git Bash for the hooks'
  shebang lines, and `setx PYTHONUTF8 1` so the mbake check can print non-ASCII output.
- Managed entries: `CLAUDE.md`, `settings.json`, `keybindings.json`, `agents/`, `commands/`,
  `hooks/`, `rules/`, `skills/`.
- `hooks/guard_rm_variable_path.py` (PreToolUse on Bash) denies `rm` arguments such as `"$DIR"/*` or
  `$DIR/Users` that reach a path from `/` when the variable is empty, and tells the agent which path
  each would delete. It runs through `uv run --script`; its first run downloads tree-sitter and pydantic.
- `hooks/guard_shellcheck_rules.py` (PreToolUse on Bash) denies commands on which ShellCheck reports
  SC2094 (same file read and written in one pipeline), SC2088 (quoted tilde), SC2146 (`find -o`
  without grouping) or SC2216 (pipe into `rm`), with why the command is wrong and the wiki link.
- `hooks/guard_reply_length.py` (Stop) sends a turn-ending reply of more than 500 words outside
  fenced code blocks back to the session, once per turn, to be shortened or resent with a first
  line saying why it needs its length.
- `settings.json` turns auto memory off (`autoMemoryEnabled: false`): sessions neither read nor
  write per-project memory files, so every standing instruction lives in `config/`.
- `audit.py` (`make audit`) prints one table per date window from the session transcripts of every
  profile: prompts, frustrated prompts, reply lengths against the cap, replies to background
  wake-ups, and Bash failures on unmatched globs.
- Hook tests: `uv run --with pytest --with pydantic==2.14.4 --with tree-sitter==0.26.1
  --with tree-sitter-bash==0.25.1 --with shellcheck-py==0.11.0.1 pytest tests -q`.
- Machine copies that conflict with the repo are kept under
  `~/.claude-config-backup/<timestamp>/<config dir>/`.
- A new profile directory is linked by `make install` after its first launch.
- Windows needs Developer Mode (or an elevated shell) to create symlinks.
- Claude Code edits `settings.json` through the link, re-serialising it; expect key reordering in diffs.
- Edits made to `config/settings.json` in the repo reached a running session only after a restart,
  and a settings change made inside that older session (e.g. `/effort`) wrote its stale copy back,
  dropping the repo edits. Restart sessions after editing `config/settings.json`.
- Not synced: `~/.claude.json`, credentials, history, projects, plugins and `skills/synced/`
  (account-synced skills Claude Code manages).
