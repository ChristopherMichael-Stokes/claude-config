# Architecture

## Distribution

[sync.py](sync.py) manages both providers. `make build` renders Codex files.
`make install` also checks destinations and creates missing links. Conflicts
block linking across the selected providers. Machine-only entries stay local.
`make status` checks generated content and links without changing them.

On POSIX systems the installer also links [cde](config/bin/cde) and [cdx](config/bin/cdx)
into `~/.local/bin`. See [account launchers](README.md#account-launchers) for usage.

### Claude Code

Claude reads the shared files directly through symlinks. The installer discovers
`~/.claude` and each `~/.claude-*` directory containing `.claude.json`. Run
`make install PROVIDER=claude` after first launching a new profile. The same
`MANAGED_ENTRIES` mapping applies to every profile.

```text
repo config/CLAUDE.md      <-  ~/.claude/CLAUDE.md       global instructions, every session
repo config/settings.json  <-  ~/.claude/settings.json   permissions, hooks, model settings
repo config/agents/        <-  ~/.claude/agents/         subagent definitions
repo config/skills/        <-  ~/.claude/skills/         skills (skills/synced/ is Claude Code's own)
repo config/rules/         <-  ~/.claude/rules/          path-scoped rules
repo config/hooks/         <-  ~/.claude/hooks/          hook scripts named in settings.json
```

## Codex adapter

`codex_adapter.py` renders ignored files in `.generated/codex/`. Global instructions combine
`config/CLAUDE.md`, `providers/codex/instructions.md` and conditional notebook guidance.
Claude loads its tool instructions from `config/rules/claude-tools.md` directly.

Both providers use the same role descriptions and bodies. Claude uses the model in
each role's frontmatter. [codex_adapter.py](codex_adapter.py) selects the model and
reasoning effort for all Codex profiles.

| Roles | Model | Effort |
|---|---|---|
| `code-cheap`, `research-cheap` | GPT-6 Luna | High |
| `code-mid`, `research-mid`, `reader` | GPT-6.2 Sol | Medium |
| `code-strong`, `research-strong`, `decide` | Active model | High |

Cheap roles require an explicit request and can fail if the API lacks Luna.
Research roles, `reader` and `decide` run read-only. Tool availability and delegation
permissions can limit independent review.

Codex refuses symlinks when loading roles. Each `agents/*.toml` is a hard link refreshed
by the build for the active Codex home.
Under `$CODEX_HOME` (default `~/.codex`), symlinks cover `AGENTS.md`,
`hooks.json` and `rules/claude-config.rules`. Native settings, memory and credentials stay local.
Personal skills link individually under `~/.agents/skills/`, excluding hidden and synced entries.
The Bash and Stop events share the Claude scripts. Codex requires hook trust and its Git prefix
rules cover direct commands only. Commands with global Git options can fall outside those rules.

## Instruction layers

- [Working standards](config/CLAUDE.md#who-follows-what) define which sections apply to
  subagents. Project instructions override shared rules. A subagent's role and brief
  govern its workflow and reporting.
- [Roles](config/agents/) divide responsibilities. Code roles edit, research roles
  investigate, `decide` reviews decisions and `reader` checks whether the evidence
  answers the user's question without seeing the intended conclusion.
- [Skills](README.md#skills) load on demand. Claude loads the [tool rules](config/rules/claude-tools.md)
  generally and the [notebook rules](config/rules/notebooks.md) for matching paths.
  Codex receives the notebook rules with an explicit file restriction.
- The root [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md) govern this checkout only.
  [settings.json](config/settings.json) disables Claude Code's automatic memory.

## Reply length hook

The [Stop hook](config/hooks/guard_reply_length.py) reads the top-level reply from JSON on
standard input. Above 500 words outside fenced code blocks, it asks for a shorter reply
or an opening line explaining the length. When `stop_hook_active` is true it allows the
reply through. Subagent replies bypass the Stop hook.

## Usage audit

[audit.py](audit.py) counts user prompts, phrases associated with frustration or status
requests, turn-ending replies, reply length and shell calls. Subagents contribute command
metrics only. [Audit tests](tests/test_audit.py) check that the word count and cap agree
with the Stop hook.

- Claude Code reports combine transcripts under `projects/` across the discovered
  configuration directories. The audit distinguishes replies to background wake-ups.
- Codex reports cover `sessions/**/rollout-*.jsonl` under the active Codex home.
  Profiles sharing that home contribute to the same report. Completed user messages
  and commands take precedence over legacy events of the same kind in each file.
  Task completion supplies final replies. A zero wake-up count is inconclusive because
  the audit cannot reliably identify Codex wake-ups.

## Bash guard hooks

`config/settings.json` registers PreToolUse hooks on the Bash tool. Claude Code runs each with the
tool call as JSON on stdin; a hook prints a `deny` decision with a reason, or nothing to allow.

| Hook | Detects | Mechanism |
|---|---|---|
| `guard_rm_variable_path.py` | `rm` arguments starting with an unguarded `$VAR/` whose tail is a glob or expansion, or collapses to an existing path from `/` | tree-sitter-bash parse of the command |
| `guard_shellcheck_rules.py` | ShellCheck SC2094, SC2088 (not in a `grep`/`rg` argument), SC2146, SC2216 | ShellCheck binary from `shellcheck-py`, JSON output; tree-sitter-bash to find the command around a finding |

Each script runs as `uv run --script` with pinned dependencies, so the first call on a machine
downloads them. A hook that fails (no network, crash) is reported by Claude Code and the command
runs unchecked. Tests in `tests/` import each hook by path and also run it as a subprocess.

## Checks

`prek.toml` defines the pre-commit checks run by `make check`: ruff, ty, typos, rumdl for
Markdown, mbake and checkmake for the Makefile, JSON validity and the Claude Code settings schema
for `config/settings.json`.
