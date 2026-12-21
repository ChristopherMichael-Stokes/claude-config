# claude-config

Shared engineering standards, roles, skills and guards for Claude Code and Codex.

## Setup

Install uv and Git. On Windows enable Developer Mode for symlinks and set
`setx PYTHONUTF8 1`. The shell hooks assume a POSIX shell.

```sh
make setup
make install
make status
```

Use `PROVIDER=claude` or `PROVIDER=codex` to select one provider. Without make use
`uv run sync.py install --provider codex`. The installer leaves existing files in place
and reports conflicts. Run it again after adding a skill, role or Claude profile.
Codex role files require the checkout and Codex home on the same filesystem.
For roles linked to this checkout, installation replaces symbolic links (paths to files)
with hard links (additional names for the same files).
Open `/hooks` in Codex to review each new or changed hook before it can run.

### Codex skill defaults

Keep all skills from this repo enabled. Among bundled and plugin skills, keep
only `openai-docs` and `video-tool:video-understanding` enabled.

On each machine, [disable the other skills](https://developers.openai.com/codex/skills/)
with `[[skills.config]]` entries in `~/.codex/config.toml`, then restart Codex.
`make install` leaves these local settings unchanged.

## Account launchers

On POSIX systems, `make install` links `cde` and `cdx` into `~/.local/bin`.
Keep that directory on your `PATH`.

- `cde` uses `~/.claude`. `cde <name>` uses `~/.claude-<name>`. Sign in on first use
  so Claude creates the profile configuration.
  Run `make install PROVIDER=claude` afterwards to link the shared configuration.
- `cdx` uses your normal Codex login and settings. `cdx <name>` selects a local
  [Codex profile](https://learn.chatgpt.com/docs/config-file/config-advanced#profiles)
  from `$CODEX_HOME/<name>.config.toml` (default `~/.codex/<name>.config.toml`).
  Create that file with your provider settings before launching it.

The first argument selects a local profile unless it starts with `-`. Use letters,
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

## Workflow

- Edit global standards in `config/CLAUDE.md` and role definitions in `config/agents/`.
  Run `make build` after edits or pulling changes. Start fresh sessions to load instructions.
- Keep project instructions in `AGENTS.md`. Add `@AGENTS.md` to the project's `CLAUDE.md`.
- Ask for a handoff, switch tools in the same worktree and say “Continue from the handoff”.
  The handoff skill records the prompt under the worktree's Git directory. Paste the returned
  prompt if the directory is unwritable.
- Run `make audit ARGS="--since 2026-12-01 --until 2026-12-07"` for separate local reports.
  Use `make status` to inspect links and stale output, `make check` for lint and schema checks,
  `make test` for the suite and `make eval` for offline provider checks.
- `make update-hooks` updates pre-commit hooks older than seven days.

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
