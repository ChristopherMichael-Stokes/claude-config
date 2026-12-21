# Claude Code tools

- Use Monitor with an until-loop on the log or process to wait for a background
  job. Claude Code blocks `sleep N` followed by reading the log.
- Use Write and Edit to create and change files. Never use heredocs or `python3 -`
  scripts for file writes. Claude Code can interpret their contents as commands.
- Use `AskUserQuestion` for the question dialog.
