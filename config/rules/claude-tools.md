# Claude Code tools

- Wait for a background job with Monitor (an until-loop on its log or
  process), never `sleep N` followed by reading the log: Claude Code blocks
  that form.
- Files are created and changed with the Write and Edit tools, never a
  heredoc or `python3 -` script that writes them: Claude Code's safety checks
  read the file's content as a command and block it.
- Use `AskUserQuestion` for the question dialog.
