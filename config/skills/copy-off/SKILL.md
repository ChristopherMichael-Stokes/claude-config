---
name: copy-off
description: >-
  Give the user a paste-ready command that copies files from this machine to the machine they are
  working from, plus the command that opens them there. Use when the user runs /copy-off or asks
  to copy, scp, sftp or "grab" an output, page, report or folder to their machine or their
  Downloads, or wants to open or view an output locally.
---

# Copy off

The user works on their own machine and reaches this one over SSH. They paste the command into
their local zsh, so it pulls from this machine.

## Host

The host is the SSH alias the user types to reach this machine, from their own words in the
conversation. If they have not given it, ask once through the question dialog.

## 1. Resolve the files

- Absolute paths for everything the user asked for, each confirmed with `ls -ld`, and the total
  size with `du -sh`.
- A file in the session scratchpad or another temporary directory is lost on reboot. Say so in
  one line; move it only if the user asks.
- A page or report that links to other local files (images, data) goes with those files: copy
  their common folder.

## 2. Write the command

One fenced block, paste-safe for an interactive zsh: no `set -e`, no `exit`, every remote path
single-quoted.

- Files: `scp '<alias>:<path>' '<alias>:<path>' ~/Downloads/`
- A folder: `scp -r '<alias>:<path>' ~/Downloads/`
- A folder over about 1 GB, or one the user will copy again after changes:
  `rsync -az --partial '<alias>:<path>/' ~/Downloads/<folder>/`, which resumes and copies only
  what changed.
- Then the command that opens the copy:
  - A file with its own viewer: the viewer's command. When the format is tied to the version of
    the library that wrote it, pin the viewer to that version, read from the project's
    environment or lockfile.
  - Anything else: the path to open it from, e.g. `~/Downloads/<folder>/index.html`.

## 3. Reply

The fenced block, then one line with the total size. Nothing else.
