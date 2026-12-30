---
name: tidy
description: >-
  Inventory what a line of work has left behind (scratch, build outputs, data stores, caches,
  stale docs, stray processes) and report a keep-or-delete recommendation for each item. Use
  when the user runs /tidy or asks to tidy, clean up, do housekeeping, or says the repo, docs or
  scratch are a mess. Deletes nothing until the user picks.
---

# Tidy

List each item and your recommendation in one table. Use comments during the inventory
to refine recommendations. Delete, move or rewrite only the rows the user approves
after seeing the table.

## Check managed storage

With `TIDY_WORKSPACE_ROOT` set, use [workspace status](workspace.md). For a space
check, report availability, overdue work and finished or retired scratch. Stop
there unless an inventory or cleanup is requested. For suspected abandoned work,
use `status --overdue` and check the listed projects' plans, code and consumers.
Keep open work, holds, unresolved runs and retained evidence. Investigate missing
or replaced paths before touching them. Review finished scratch for unique evidence.

## Find the leftovers

- Uncommitted and untracked files: `git status --short`, plus the ignored directories the
  project uses for scratch, outputs and data (its instruction files name them).
- Session scratch directories that still hold something a later stage reads.
- Data stores, model weights, downloaded footage and caches, inside the repo and in the
  user-level cache directories the project writes to.
- Docs for agents: files no index links to, files describing work that is finished or
  rejected, and several files covering the same thing.
- Processes this work started that are still running, and the ports they hold.
- Use filesystem counters for free space. Use `du` only for the individual items
  needing a size. Avoid walking a whole managed root. Never open large data files
  to judge them.

## Classify each item

Work out the status from the project's tracker, decision log and `git log`, not from memory:

- shipped: the result is in the production code;
- rejected: the method was dropped and the decision is recorded;
- in progress or paused: a later stage still reads it;
- unknown: say so.

## Recommend

- Delete: leftovers of shipped or rejected work once decisions and reproducible evidence
  are preserved. For unique evidence still needed, recommend "lift out, then delete" and
  name what to preserve and where.
- Keep: anything a queued or paused stage reads, and caches or downloads that are slow to
  regenerate, unless disk is tight.
- Merge or retire: docs that overlap or describe finished work. Name the surviving file.
- Stop: stray processes, with the command that stops each.
- Leave session transcripts alone.

## Reply

Lead with the total space the proposed deletions would free. Show the full table
in chat, largest first, including every item you recommend keeping. Give each
item's path, description, size, status, recommendation and cost to regenerate.
For finished managed scratch, show both the current and proposed retired paths.

The 180-word target and the rule to put longer material in a file do not apply
to this inventory. If asked by a length check to shorten it, explain that the
user needs every row to choose and keep the table intact. Save a scratch copy
only if it helps you track the user's choices.

## After the user picks

- Lift results out before deleting anything that holds them, then delete only the approved
  rows.
- After approval to move managed scratch, use `retire` and recheck status. Delete
  only the literal retired path with its own deletion approval. Retirement alone
  frees no space.
- Tracked files with no uncommitted changes can be removed with `git rm`. Untracked files and
  tracked files with uncommitted changes are removed only when their row was approved.
- Regenerate any docs index the project keeps, run the project's checks, and report what was
  removed and how much space it freed.
- Commit only on explicit request and follow the project's commit rules.
