---
name: fresh-review
description: >-
  Review a scoped piece of work from scratch against its goal and recommend whether to keep, change or
  replace it. Runs only when the user types /fresh-review.
disable-model-invocation: true
---

# Fresh review

Judge the work against its goal, as if none of it had to survive. Use a session that didn't build
it. If this session did, write a handoff with only the agreed scope below and where the evidence is.
Leave out your own conclusions, give the user the prompt to start it, then stop.

## Agree the scope

Take these from the user's prompt. Ask for any that are missing, and never fill in the first three
yourself:

- **Goal:** what the finished work has to do.
- **Why now:** what prompted the review or rework, and the decision it will settle.
- **Scope:** which parts are in and which are out.
- **Limits:** allowed inputs, where it has to run, and running work that must not be disturbed.
- **Keep:** anything that must stay. Everything else in scope is open, including the approach itself.

Read them back with a draft of the answer left blank. Wait for a yes.

## Investigate

1. Read the goal, the decisions and past research, then the code and the latest attempts. Cover everything
   in scope, not only the part being debugged. Report a cause outside the scope in one line.
2. Check the claims that matter against saved outputs, using cheap tests on copies. Put the best earlier
   result and a trivial guess beside the current one.
3. Work out how you would build it today if nothing existed. Research whole approaches as well as
   replacements for parts, newest first. Compare the current approach with a genuinely different one.
4. Find what was ruled out for a reason that no longer holds.
5. Have `decide` attack the conclusions, with the draft and the raw evidence.

## Report

Change nothing in the repo. Write one findings file outside Git and give its full path:

- the verdict in one sentence: keep going, change course or replace it
- what is broken, worst first, and what works and should be kept, each with its evidence
- what to do next, in order, and what each step would settle
- what the review could not show

Start no fix until the user picks one. Put what they accept in the part's `status.md`.
