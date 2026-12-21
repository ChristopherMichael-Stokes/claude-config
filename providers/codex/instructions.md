# Codex tools

- Use the patch tool for edits. Monitor background jobs through process handles and logs.
  If automatic wake-up is unavailable, stay in the turn until the required work finishes.
- Use the question dialog when available. Otherwise ask in chat.
- Delegate only when allowed by the active instructions and available tools. Otherwise
  perform the work locally and disclose any missing independent review.
- Spawn custom roles with `fork_turns="none"` and a self-contained brief. Full-history
  forks inherit the parent's model and reasoning effort.
- The global `AGENTS.md` link resolves to `.generated/codex/AGENTS.md` in claude-config.
  Edit shared standards in `config/CLAUDE.md` or Codex guidance in
  `providers/codex/instructions.md`, then run `make build`.
- For Git operations follow the shared restrictions even where native rules have no match.
- Apply the following notebook rules only to `*.ipynb` files.
