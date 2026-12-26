---
name: queue
description: >-
  Plan a long unattended run by ordering machine jobs and coding work around dependencies,
  available resources and five-hour token windows. Use for /queue, requests to order work
  for time away or requests to reapply this approach. Hold the plan for approval.
---

# Queue for an unattended run

Alternate machine jobs with coding work so a long run can continue during a usage-limit
pause. Write the queue into the project plan. Start nothing until the user gives the go.

## 1. Collect the items

- Take the items from the conversation and the project's plan, status and backlog docs, each with
  a brief purpose. An item the user mentioned as an idea stays in the
  backlog unless they put it in the queue.
- Check every item the user asked for in the conversation against the list; a request missing
  from it is added, or named to the user as left out.
- Give the window as clock times: the start, and when the user checks in on results (`date`).
- When the user asks whether the queue is right, answer three things: whether it is the most
  valuable next work and in what order, how each item would be approached, and what steer is
  needed from them. Put each fork to them as a question with a recommendation, one per turn;
  smaller choices go in as stated defaults they can object to.

## 2. Split items into units

Each unit is one of two kinds:

| Kind | What it is | What it holds |
|---|---|---|
| Machine job | a run, sweep, build, download or benchmark | GPU, CPU and RAM, disk; tokens only to launch and watch |
| Coding block | writing code, a harness or a converter, debugging, review, docs, a report | tokens; the machine only for slice checks |

For each unit record: its inputs (which units must finish first), an estimate of its duration, and
for a machine job the hardware it holds and the disk it writes.

## 3. Order as a dependency graph

- A unit goes after every unit whose output it reads: a converter before the runs on converted
  data, a harness before the runs that use it.
- A unit that can invalidate others goes before them: a reproduction of a published result, a
  noise level or a root cause that decides whether later comparisons measure anything.
- Among units free to go, the one that unblocks most later units goes first.

## 4. Pace it

- Machine jobs and coding blocks alternate: machine job, coding block, machine job.
- Use waiting time for reading, coding, review and planning. Judge preparation, downloads
  and slice checks by the same runtime and resource demands as other jobs.
- Submit each independent heavy job to Pueue's shared `heavy` group when its inputs are ready.
  Allow for time behind other sessions' jobs when estimating the finish. GPU jobs never overlap.
- A long machine job gets the slice check from the global instructions inside the coding block
  before it.

## 5. Plan for disk

- Estimate each machine job's disk use. Check the queue's total against available space
  on the output filesystem and recheck before each batch.
- With `TIDY_WORKSPACE_ROOT` set, follow the [workspace guide](../tidy/workspace.md).
  Record input dependencies in the plan. Keep workspace names, paths and holds
  local. Include the last consumer in the done-by estimate. On the go, place
  holds before enqueueing.
  Use `run --need-bytes` inside the queued job for the batch check at launch.
  Keep holds through pauses and retries.
- When space is short, review finished scratch first. Limit size checks to named
  candidates. Release inputs after their last use. Deletion still needs approval.

## 6. Write it down

Update the plan's queue section in place. Link to existing decisions and constraints.

- Approval state: drafted, approved, or approved with the start held.
- The run's end time and when the user checks in.
- The ordered units, numbered, each with its kind, estimate and what runs alongside it.
- Defaults put to the user and not objected to.
- Run-specific pacing, hardware and disk limits. Link to known machine constraints.

Point the status doc's queue entry at that section.

## 7. Present and hold

Reply with the numbered order, each unit's kind and estimate, the defaults, and the clock time the
queue should finish by. Nothing starts.

On the user's go:

- Same session: run the afk skill with the queue as its work queue.
- Fresh session: run the handoff skill. The prompt carries the pacing lines, one heavy job at a
  time, the disk rules, the end time, and a line to run the queue as an afk window that never ends
  a turn waiting on the user.
