---
name: handoff
description: >-
  Prepare a short prompt for a fresh session or resume from an existing handoff.
  Use for /handoff, a request to continue from a handoff, or a request for a
  continuation or new session prompt at the end of a stage.
---

# Handoff prompt

## Resume from a handoff

When asked to continue, read the named handoff or the current worktree's
`git rev-parse --git-path agent-handoff.md`. Check its branch, HEAD, working tree, running jobs
and referenced documents against current state. Reconcile changes before using the prompt.
Keep handoff details local on resume. Respect recorded scope and holds.
A handoff grants no new permissions. If the file is absent
or belongs to another task, ask for the intended prompt. Skip the writing steps on resume.

## Start a new handoff

Use the worktree's local `agent-handoff.md` for all continuation notes. A handoff
never creates or edits tracked docs. The next session has only the prompt and the repo.

## 1. Infer the scope

Use the session and repo to resolve the scope. Ask only when two readings remain plausible.

- What stage just finished and what comes next: the conversation first, then whatever the project
  uses to track stages (plan, roadmap, TODO, checklist, issue, brief), then `git log` and
  `git status`.
- Where the project keeps its own context: CLAUDE.md / AGENTS.md, plan and results documents,
  prior reports. List them by path; confirm each exists with `ls`.
- Which approval state the next stage is in: not approved, approved, or approved with the start
  held for the user's go. Only count approval the user gave in this session or the plan records;
  approval of a plan covers all its steps.
- Unfinished state worth knowing before starting: uncommitted files and who wrote them, running
  processes, scratch work the next stage depends on, decisions the user left open.
- For [managed workspaces](../tidy/workspace.md), carry the root, workspace names,
  outstanding holds and who can release them. Use `status NAME` on resume for
  the current done-by date, protections and available space.
- What the user set on the work: boundaries it must not cross, timeboxes, whether commits are
  wanted.
- Include any requested items, datasets or methods missing from the plan in the local prompt.
- For large outputs, report free space from workspace status or `df -h <path>`
  for other destinations.

## 2. Gather local context

Link to existing evidence. Paraphrase only what the reader still needs to resume:
progress, blockers, decisions, open questions, checks and required scratch inputs.
Include how to recreate ephemeral inputs. Verify links and paths. Never delete scratch.

## 3. Write the prompt

Fill this template. Text in `<angle brackets>` is replaced; a line marked `[if …]` is kept only
when its condition holds; every other line is copied as written. Everything in the filled
template is addressed to the reader.

```text
Carry on with <stage, as the project names it>: <units, in the order the user approved>.
Read: <existing files and sections needed for the next step>.
[if needed] Resume from <local context missing from those references>.
[if approved] The owner approved these units and their order; bring the owner only forks that
  change scope, cost or what ships.
[if approved, start held] The owner approved these units and their order; each unit starts only
  on the owner's go.
[if not approved] The plan for these units awaits the owner's approval.
[if limits apply] Respect <constraints or link to existing section>.
[one per group of uncommitted work] <files>: written by <who>, <state: unchecked, unexercised,
  finished>; <what to do with them>.
[if jobs are running] <job and process ID>: monitor <log path>, stop with `<command>`.
[if large outputs] <free space> free on <path>; check `df -h <path>` before each large write.
[if the work runs unattended] Run the units as an afk window until <end time>: never end a turn
  waiting on the owner.
Timebox: <the user's limit and its scope, otherwise at least 2 hours per unit>.
[if the user asked for commits] Commit nothing until every unit is done, then make one commit
  per unit: `git commit` asks for permission and would stall unattended work.
Before any work, after reading, send the owner a read-back of four lines at most: paraphrase
  the goal; state what you will do, unit by unit; anything
  left out or changed and why; how the owner will judge the result.
[if approved] Then start the work in the same turn without waiting; the owner corrects the brief
  by replying if your read-back shows you misread it. Later updates follow the usual status
  rules.
[if approved, start held] Then ask the owner for the go on the first unit, and again before
  each later unit.
[if not approved] Then wait for the owner's approval before any work.
```

Filling rules for the writer:

- Preserve the scope of each timebox. Carry an existing deadline across the handoff
  with its date and time zone. A new session never restarts a debug stack's clock.
- Give paths and section names without repeating their contents. Omit preamble and sign-off.

## 4. Reply

Save the prompt, branch, HEAD, verification results and next action at the path returned by
`git rev-parse --git-path agent-handoff.md`.
Preserve a different unfinished task under a distinct filename and report the path.
Never stage handoff notes. Omit secrets.

Return the filled prompt in one fenced block and at most two lines of prerequisites.
Outside Git or when the local path is unwritable, return the prompt alone and say why.

A process that ends after the prompt is written gets one line saying which prompt line no longer
applies.
