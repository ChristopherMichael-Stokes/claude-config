# claude-config

This repo is where I try out engineering workflows for Claude Code and Codex.
Both tools share [working standards](config/CLAUDE.md), [roles](config/agents/),
[skills](#skills) and [hooks](#hooks). The [usage audit](#evaluate-a-workflow)
helps identify where a workflow costs time or needs repeated intervention.

## Setup

Install Git, uv and Make. On Windows enable Developer Mode for symlinks and run
`setx PYTHONUTF8 1`. The shell hooks assume a POSIX shell.

```sh
make setup
make install
make status
```

`make setup` installs the pre-commit hooks. `make install` checks for conflicts before
linking either provider. `make status` reports missing links, conflicts and stale output.
Run the installer again after adding a skill, role or Claude profile.

To select one provider, use `make install PROVIDER=claude` or `make install PROVIDER=codex`.
Without Make, use `uv run sync.py install --provider codex` for Codex.
Codex roles use hard links, so the checkout and Codex home must share a filesystem.
Installation converts existing role symlinks to this checkout into hard links.
Open `/hooks` in Codex to review each new or changed hook before it can run.

### Codex skill defaults

Keep all skills from this repo and the bundled `openai-docs`, `review-agent` and
`match-settings-to-the-task` skills. [Disable other bundled skills](https://developers.openai.com/codex/skills/)
with individual `[[skills.config]]` entries in `~/.codex/config.toml`.

Keep Video Understanding for reviewing recordings. Set [apps and plugins](https://developers.openai.com/codex/config-reference/)
off by default in the same file so new ones stay off until explicitly enabled.
The app provides the video tools and the plugin supplies `video-tool:video-understanding`.
These settings survive changes to plugin version paths.

```toml
[apps._default]
enabled = false

[apps.connector_openai_video_tool]
enabled = true

[plugins._default]
enabled = false

[plugins."video-tool@openai-curated-remote"]
enabled = true
```

Restart Codex and check `/skills` and `codex plugin list --json` on each machine.
`make install` leaves these local settings unchanged.

## Account launchers

On POSIX systems, `make install` links `cde` and `cdx` into `~/.local/bin`.
Keep that directory on your `PATH`.

- `cde` uses `~/.claude`. `cde <name>` uses `~/.claude-<name>`. Sign in on first use
  so Claude creates the profile configuration.
  Run `make install PROVIDER=claude` afterwards to link the shared configuration.
  Use `cde resume` to pick a conversation or `cde resume <id-or-name>` to resume one.
  For a running background session, use `cde attach <id-or-name>`. Put the profile
  before the command when using a separate account, as in `cde <name> resume`
  or `cde <name> attach <id-or-name>`.
  An empty `~/.claude-<name>/.cde-use-default` file makes that name an alias for
  the default account on this machine. Only `cde` reads it.
- `cdx` uses your normal Codex login and settings. `cdx <name>` selects a local
  [Codex profile](https://learn.chatgpt.com/docs/config-file/config-advanced#profiles)
  from `$CODEX_HOME/<name>.config.toml` (default `~/.codex/<name>.config.toml`).
  Create that file with your provider settings before launching it.
  Use `cdx <name> resume` to pick a session or `cdx <name> resume --last` to reopen
  the latest one. Codex restores that session's saved directory permissions.

The first argument selects a local profile unless it starts with `-` or is one of
`cde`'s reserved commands, `resume` and `attach`. Use letters,
digits, underscores or hyphens in names. Options such as `cde --help` and `cdx --help`
pass through to the default account.

### Example Codex API profile on Linux

On Linux with a Secret Service keyring such as GNOME Keyring, install
[`secret-tool`](https://manpages.debian.org/trixie/libsecret-tools/secret-tool.1.en.html)
(from the `libsecret-tools` package on Ubuntu). Enter the token at the password prompt.

```sh
secret-tool store --label='Codex API token' app codex profile api
```

Save the following as `api.config.toml` in `$CODEX_HOME` (default `~/.codex`).

```toml
model_provider = "api"
model = "your-endpoints-model-id"

[model_providers.api]
name = "API endpoint"
base_url = "https://your-endpoint.example/v1"
wire_api = "responses"

[model_providers.api.auth]
command = "secret-tool"
args = ["lookup", "app", "codex", "profile", "api"]
```

Set `base_url` to the endpoint's API base, which must serve the Responses API.
Run `cdx api`. Codex reads the token directly from the keyring through
[command-backed authentication](https://learn.chatgpt.com/docs/config-file/config-advanced#custom-model-providers).
With another password manager, set `command` and `args` to its noninteractive
lookup command that writes only the token to standard output.
The alias is the filename prefix, so `cdx api exec "Review this change"` uses
the same profile. Profiles share the Codex home, including local history
and installed configuration.

## Skills

| Task | Skill |
|---|---|
| Investigate a failure, reuse earlier findings and verify the fix against the original case | [debug-stack](config/skills/debug-stack/SKILL.md) |
| Measure where time goes and check that optimisations preserve results | [profile-optimise](config/skills/profile-optimise/SKILL.md) |
| Agree on the question and the views needed to answer it | [visual-review](config/skills/visual-review/SKILL.md) |
| Order work by dependencies and resources, then wait for approval | [queue](config/skills/queue/SKILL.md) |
| Carry out approved work while away and report by a deadline | [afk](config/skills/afk/SKILL.md) |
| Resume work in another session or provider in the same worktree | [handoff](config/skills/handoff/SKILL.md) |
| Prepare a command to pull results from a remote machine | [copy-off](config/skills/copy-off/SKILL.md) |
| Inventory leftovers and recommend what to keep or remove | [tidy](config/skills/tidy/SKILL.md) |
| Turn the working notes of a settled part into its lasting docs | [settle-docs](config/skills/settle-docs/SKILL.md) |
| Judge a scoped piece of work from scratch against its goal, only when typed | [fresh-review](config/skills/fresh-review/SKILL.md) |
| Set a project up so its maintainer can hold all of it in their head, only when typed | [human-overview](config/skills/human-overview/SKILL.md) |

Ask to start a debug stack and optionally give it a deadline. The whole investigation
shares that deadline unless you limit it to one branch. Each open question keeps a
return test so another session can pick up where the investigation stopped.

To switch tools, ask for a handoff, open the same worktree and say “Continue from the
handoff”. The prompt lives in the worktree's Git directory. Paste the returned prompt
if that directory is unwritable.

## Manage investigation storage

The [workspace manager](config/skills/tidy/workspace.md) runs on Linux and macOS
through uv with Python's standard library. It separates scratch from retained
results, records queued and paused consumers, and reports available space without
scanning output trees. Each investigation has an expected finish date.
`status --overdue` lists open work past that date for review. It never deletes files.

The first session through `cde` or `cdx` creates `~/.tidy-workspaces`.
Both launchers give new sessions write access to that shared directory, including
the registry and retained results across projects. Direct `claude` and `codex`
invocations bypass this setup. Projects need no dependency or tracked configuration.
A hard storage limit requires a bounded filesystem or an operating system quota.
[How storage is tracked](ARCHITECTURE.md#workspace-storage).

## Evaluate a workflow

Use comparable periods to look for changes in status requests, reply length or shell
errors. The audit prints a separate report for each provider using inclusive local dates.

```sh
make audit ARGS="--since 2026-12-01 --until 2026-12-07"
```

The audit flags phrases associated with frustration. Check the underlying examples
before attributing a change to a rule. See [how the audit counts events](ARCHITECTURE.md#usage-audit).

## Change the configuration

Edit shared sources under `config/`. Keep project instructions in the project's `AGENTS.md`
and include `@AGENTS.md` in its `CLAUDE.md`. Run `make build` after edits or pulls and
start fresh sessions to load the instructions. See [Architecture](ARCHITECTURE.md)
for the provider-specific paths.

| Command | Purpose |
|---|---|
| `make check` | Run formatting, lint, type and schema checks |
| `make test` | Run the full test suite |
| `make eval` | Build and run the offline provider tests |
| `make update-hooks` | Update pre-commit hooks with a seven-day cooldown |

## Hooks

- `guard_rm_variable_path.py` denies `rm` arguments like `"$DIR"/*` that would reach a path from `/`
  if the variable were empty.
- `guard_shellcheck_rules.py` denies commands with ShellCheck SC2094 (read and write the same file
  in one pipeline), SC2088 (quoted tilde, except in a `grep`/`rg` argument), SC2146 (ungrouped
  `find -o`) or SC2216 (pipe into `rm`).
- `guard_reply_length.py` sends a reply far over the target length (outside code blocks) back once to
  be shortened.
- `save_conversation.py` gives the `second-look` role a file holding what the user typed and the
  latest part of the conversation.

## Local state

- Restart sessions after editing `config/settings.json`. A running session keeps its old copy, and
  a setting changed inside it (e.g. `/effort`) writes that copy back over the repo edits.
- Claude Code rewrites `settings.json` through the link, so diffs can show reordered keys.
- Claude Code's automatic memory is off. Keep standing instructions in the shared or
  project configuration.
- Credentials, account metadata, history, projects, plugins and Claude's `skills/synced/`
  contents stay local.
