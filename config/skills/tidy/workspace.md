# Investigation workspaces

Run routine workspace commands yourself. The user decides what to clean up
and whether to set a hard storage limit.

Reuse one workspace per investigation across sessions and queued commands.
Keep workspace details in the local registry and [handoff](../handoff/SKILL.md).
On resume use `status NAME`.

## How sessions find storage

`cde` and `cdx` create `~/.tidy-workspaces` on first use, set
`TIDY_WORKSPACE_ROOT` and grant new sessions access to the shared directory.
Codex restores saved permissions on resume. An older session may need approval
to write to the provided root. No per-project setup or startup inventory is needed.

An explicit `TIDY_WORKSPACE_ROOT` selects an already initialized store. If
validation fails, check the recorded path and mount. Never initialize a
replacement to silence an error. A hard limit requires a bounded volume or
quota. The tool neither sets nor verifies quotas.

Run [workspace.py](workspace.py) with `uv run --script` from the project directory.
The examples use the Codex skill link. For Claude Code set `workspace_tool` to
`$HOME/.claude/skills/tidy/workspace.py` or the corresponding profile path.

## Write scratch and results separately

Run the wrapper from the project checkout. Use the project's existing output
options to pass destinations at launch. Keep the wrapper, environment variables
and machine paths out of the project's tracked code, configuration and docs.

```sh
workspace_tool="$HOME/.agents/skills/tidy/workspace.py"
uv run --script "$workspace_tool" new example --done-by 2027-01-15 --purpose "Compare conversions"
uv run --script "$workspace_tool" run --scratch-cwd example -- sh -c '
  printf "%s\n" temporary > converted.txt
  wc -c < converted.txt > "$WORKSPACE_KEEP/bytes.txt"
'
```

- Use a unique name starting with a letter or digit. Other allowed characters
  are dots, underscores and hyphens. The creating directory identifies the owner.
- Replace the example date with the expected last day of work, including queued
  consumers. Use the plan or estimate it yourself without asking. Give a short
  purpose that points back to the code or project notes.
- Wrap a batch once with `run`. It keeps the calling directory unless given
  `--scratch-cwd`. It sets `WORKSPACE_SCRATCH`, `TMPDIR`, `TMP` and `TEMP` to scratch.
  Choose `WORKSPACE_KEEP` for results, run records and raw evidence needed later.
  Programs with their own output or cache paths need those paths set explicitly.
- Check space once per batch. Pass `--need-bytes` with the estimate to `new` for
  immediate writes or to `run` before the name for a later batch. The check
  reserves no bytes. Check other output filesystems separately.
- Keep a named hold for detached commands or other processes reading scratch.
  Run protection ends with the foreground command. Never replace workspace
  directories, mount filesystems beneath them or remove their hidden markers.

## Find work past its expected finish

`new` flags overdue work with a count. For a routine space check, stop there.
For review, `status --overdue` shows only open workspaces past their local
done-by date. Check each owner's project notes, relevant code and queued
consumers before concluding that work has stopped. Keep uncertain work open.

Use `reschedule NAME YYYY-MM-DD` when the plan changes or when resuming an
undated workspace. Undated work stays out of the overdue list. A missed date
never releases a hold, finishes work or authorizes cleanup.

## Protect queued and paused work

```sh
uv run --script "$workspace_tool" hold example benchmark
```

Place the hold on the input before queuing its consumer. Pass the absolute tool
and root paths to the queued command. Use `run` inside the queue so it checks
the destination when work actually starts. Give each consumer its own name.
Keep its hold through pauses, failures and retries.

```sh
uv run --script "$workspace_tool" release example benchmark
uv run --script "$workspace_tool" finish example
```

Release only after the named consumer no longer needs the input. Finish after
all work is complete. This closes the workspace to new commands and holds.
If the wrapper dies, `status` may show an outstanding run ID. Verify the command
and its descendants have stopped and the files are safe before using
`recover NAME RUN_ID`. Recovery clears that run record only.

## Review finished scratch

Check for unique evidence before requesting approval to retire scratch.
`retire NAME` moves `NAME/scratch` to `NAME/retired`, leaving `NAME/keep` in place.
The move frees no space. Recheck status and use the normal [deletion
approval](SKILL.md#after-the-user-picks) for the exact retired path.

Status reports filesystem space at the managed root. It reads registration and
directory metadata without listing payloads. It cannot attribute a change in
free space to a particular workspace. Measure only individual candidates when
the decision depends on their size.

## Recover from a full volume

The SQLite registry shares the workspace limit. If it cannot write, preserve
the registry, its journal and the output directories. Restore space through
approved cleanup elsewhere on the same volume or adjust the limit with the
owner's approval. Check `status` again. An interrupted creation can leave an
unregistered directory at the requested name. An interrupted retirement can
leave `retired` present while the registry still says `finished`. Inspect those
paths before retrying. Do not discard an unregistered directory or clear an
interrupted run on the strength of its age.
