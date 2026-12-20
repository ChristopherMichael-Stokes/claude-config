# Architecture

## Distribution by symlink

`sync.py` links each name in its `MANAGED_ENTRIES` from `config/` into every Claude config
directory: `~/.claude`, plus each `~/.claude-*` directory holding a `.claude.json`. Claude Code
writes that file into the directory named by `$CLAUDE_CONFIG_DIR` on first launch, so each account
profile launched that way is found without being named here; a new profile is linked by running
`make install` after its first launch. Claude Code then reads the repo files directly; there is no
build or copy step, and a commit on one machine reaches another by pull plus `make install`.

```text
repo config/CLAUDE.md      <-  ~/.claude/CLAUDE.md       global instructions, every session
repo config/settings.json  <-  ~/.claude/settings.json   permissions, hooks, model settings
repo config/agents/        <-  ~/.claude/agents/         subagent definitions
repo config/skills/        <-  ~/.claude/skills/         skills (skills/synced/ is Claude Code's own)
repo config/rules/         <-  ~/.claude/rules/          path-scoped rules
repo config/hooks/         <-  ~/.claude/hooks/          hook scripts named in settings.json
```

The installer checks all destinations before linking. Conflicts block installation.
Machine-only entries stay local. Status reports missing links and diffs replaced files.

## Codex adapter

`codex_adapter.py` renders ignored files in `.generated/codex/`. Global instructions combine
`config/CLAUDE.md`, `providers/codex/instructions.md` and conditional notebook guidance.
Claude loads its tool instructions from `config/rules/claude-tools.md` directly.

Each role shares its description and body. Claude uses the model in frontmatter.
Codex profiles share one routing policy. Use GPT-6 Luna for cheap and GPT-6.2 Sol for mid
and reader, accepting possible API errors on cheap roles. Cheap uses high reasoning effort,
mid and reader use medium, and strong and decide inherit the active model at high effort.
Research, reader and decide run read-only. Tool availability and active
delegation permissions can limit independent review.

Codex refuses symlinks when loading roles. Each `agents/*.toml` is a hard link refreshed
by the build for the active Codex home.
Under `$CODEX_HOME` (default `~/.codex`), symlinks cover `AGENTS.md`,
`hooks.json` and `rules/claude-config.rules`. Native settings, memory and credentials stay local.
Personal skills link individually under `~/.agents/skills/`, excluding hidden and synced entries.
The Bash and Stop events share the Claude scripts. Codex requires hook trust and its Git prefix
rules cover direct commands only. Commands with global Git options can fall outside those rules.

## Instruction layers

- `config/CLAUDE.md` holds the user's working preferences for all projects. Its "Who follows what"
  section splits them between the top-level session and subagents.
- `config/agents/` defines the subagent tiers it names: `code-*` edit, `research-*` read,
  `decide` reviews, `reader` reads a results page or report as someone who has seen none of the
  work. Each definition sets model and tools in frontmatter; where a definition and
  `config/CLAUDE.md` disagree, the definition wins.
- `config/skills/` packages procedures loaded on demand; `config/rules/` holds instructions scoped
  by file glob (`paths:` frontmatter).
- Repo-level `CLAUDE.md`, `AGENTS.md` and this file apply only to sessions working in this repo.
- `config/settings.json` sets `autoMemoryEnabled` to false. Claude Code's auto memory is a set of
  files per project and per config directory that a session writes on its own and loads at start;
  with it off, a standing instruction exists only in `config/` and in a project's own instruction
  files.

## Reply length hook

`config/settings.json` registers `guard_reply_length.py` as a Stop hook, which Claude Code runs
when the top-level session is about to end its turn, with the reply text as JSON on stdin. A reply
of more than 500 words outside fenced code blocks is answered with a `block` decision whose reason
goes back to the session, which then writes a shorter reply or resends the long one opened by a
line saying why it needs that length. The payload's `stop_hook_active` flag is true on that second
attempt, and the hook then lets the reply through whatever its length.
Subagent replies do not pass through Stop hooks.

## Usage audit

Codex reports use `sessions/**/rollout-*.jsonl` under the active profile. Completed user
messages and command executions take precedence over legacy events of the same kind per file.
Task completion supplies final replies. Codex wake-ups cannot be distinguished reliably.
Nested rollouts contribute only command metrics.

`audit.py` reads the session transcripts under `projects/` in every config directory that
`sync.py` finds and prints one `metric | value` table for a date window: prompts typed, prompts
matching a frustration pattern, turn-ending replies and their length against the reply cap,
replies to background wake-ups, and Bash calls that failed on an unmatched glob. Its docstring
defines each metric. Its reply word count and cap mirror the reply length hook's; a test asserts
that the two agree.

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
