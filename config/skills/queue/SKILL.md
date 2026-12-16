---
name: queue
description: >-
  Build and order a queue of work for a long unattended run (overnight, a day or more) so it makes
  full use of the time, the machine and the 5-hour token windows: a dependency graph of machine
  jobs and coding blocks that alternate, written into the project's plan and held for the user's
  go. Use when the user runs /queue, asks to queue up or order work for while they are away, or
  asks to reapply the queue ordering approach.
---

# Queue for an unattended run

Two budgets limit a long run: the machine (one heavy job at a time) and tokens (5-hour usage
windows). Coding and debugging spend tokens and leave the machine idle; long runs hold the machine
and spend few tokens. A queue that alternates the two keeps both busy, and a usage-limit pause that
falls during a long run costs no machine time.

Building the queue starts nothing. The queue is held until the user gives the go.

## 1. Collect the items

- Take the items from the conversation and the project's plan, status and backlog docs, each with
  the user's own words for what it is for. An item the user mentioned as an idea stays in the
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
- While a machine job runs, parallel work is limited to small prep for the next machine job (its
  brief, inputs, downloads, a slice check), to stay inside the token window.
- Each coding block ends by launching the next machine job, so the machine is busy if the token
  limit is hit.
- One heavy job at a time; GPU jobs never overlap.
- A long machine job gets the slice check from the global instructions inside the coding block
  before it.

## 5. Plan for disk

- Estimate each machine job's disk use; check free space against the queue's total.
- When free space is short, run the tidy skill before the go.
- Working rules for the run: free space checked before each batch; each run's workspace copies
  deleted once its result is written.

## 6. Write it down

Write a section into the project's plan doc, `Queue, <date>`:

- Approval state in the user's words: drafted, approved, or approved with the start held.
- The run's end time and when the user checks in.
- The ordered units, numbered, each with its kind, estimate and what runs alongside it.
- Defaults put to the user and not objected to.
- Working rules for the run: the pacing lines, hardware limits, disk rules, and the machine's
  known traps from the project's docs (commands that crash it, jobs that cannot share it).

Point the status doc's queue entry at that section.

## 7. Present and hold

Reply with the numbered order, each unit's kind and estimate, the defaults, and the clock time the
queue should finish by. Nothing starts.

On the user's go:

- Same session: run the afk skill with the queue as its work queue.
- Fresh session: run the handoff skill. The prompt carries the pacing lines, one heavy job at a
  time, the disk rules, the end time, and a line to run the queue as an afk window that never ends
  a turn waiting on the user.
