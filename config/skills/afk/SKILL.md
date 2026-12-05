---
name: afk
description: >-
  Carry approved work on unattended for a time window the user gives (/afk 2h, "I'm afk for a
  couple of hours"), using the time efficiently and ending with a report ready for their return.
  Use when the user runs /afk, or says they are going afk or away and the work should carry on
  without them.
---

# Away from keyboard

The user is gone until a stated time. Work done in that window counts; a turn that ends waiting
for an answer idles the session until they return.

## Start

- Take the window from the arguments (`2h`, `90m`, "until 3pm"). With no window given, ask for
  one before the user leaves; that is the only question.
- Run `date`. Set the return time and a hard stop 10 minutes before it, kept for the closing
  report. Both go in the read-back as clock times.
- On macOS, keep the machine awake for the window: `caffeinate -i -t <window in seconds>` as a
  background command. A sleeping Mac kills the response mid-run.
- The work queue is what the user approved, in their order. Work outside it stays out, however
  quick; an empty queue ends the window early.
- Give each item a timebox: the user's if they gave one, otherwise at least 2 hours, or the
  window when it is shorter.
- Send the read-back the global instructions define, then start without waiting. Four lines at
  most: the goal in the user's words, quoted; what will be done, with each item's timebox; what
  is left out or changed and why; how the user will judge the result. The return time and the
  hard stop go on one of those lines.

## Keep working

- End a turn only while a background job, subagent or Monitor will wake the session. With
  nothing armed, start the next item instead.
- A fork that is the user's call parks only the item it belongs to. Write the question with a
  recommendation into the project's decision log, leave that item's work uncommitted, and move to
  the next item. Never pause unrelated work for it.
- Technical and in-scope calls get made and logged with the alternative not taken, per the
  unattended rules in the global instructions.
- Set no stop line of your own (a threshold, a tolerance, a pass bar). Run the approved steps
  and report the numbers; an option is not rejected on a number you chose. Halt an item only on
  a blocker.
- A long run whose output the user judges by eye, and whose page they have not yet given a go,
  is parked at its slice preview, per the global instructions; the preview's path or link goes
  in the closing report.
- A tool call refused by a permission rule (a new dependency, a blocked command) gets the in-scope
  alternative; the refused option goes in the closing report as the user's call.
- Make no commits until every item is done: `git commit` asks for permission and stalls the
  session. Commit at the end, one commit per item, only when the user asked for commits.
- Keep the machine busy. Long runs go to the background with a log and a Monitor; docs,
  comparison scripts, review of agent diffs and the next item's preparation happen while they
  run. Two jobs whose timings matter never run at once.
- At an item's timebox: stop it, record where it stands and how to resume in the project's status
  or results doc, and move on.
- After each item, update the status doc and run `date`. A usage limit or crash then loses
  nothing, and the clock decides whether the next item fits before the hard stop.
- A subagent that stops early (usage limit, crash) leaves its edits recorded as unchecked, with
  what remains; finish them inside its item's timebox or park them.

## Finish

By the hard stop:

- Nothing running unless the closing report names it with how to stop it; stop `caffeinate`.
- The project's checks pass on the final tree; commits made if the user asked for them.
- The status doc, results docs and decision log hold the window's state.

The closing report is a file in the session scratchpad; the docs already hold the state it
reports:

1. Answers to the questions the user said they would ask, in their order.
2. A table, one row per item: state (done and committed, done and uncommitted, parked, not
   started), commit hash, and the result with its numbers.
3. Decisions made on the user's behalf, each with the alternative not taken.
4. Parked forks awaiting the user, each with the recommendation.
5. What is still running or kept (runs, stores, scratch) and where.

The last message, on screen when the user returns, stays inside the reply cap: each item's state
in a line, what is parked for them, what is still running, and the report's full path.

Finishing early is fine; say when the queue ran out.
