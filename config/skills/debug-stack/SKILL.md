---
name: debug-stack
description: >-
  Investigate a failure depth first, keep a live stack of open questions and verify fixes
  against the original failure. Use when asked to start or resume a debug stack, push or
  pop a debugging question, or continue an investigation whose plan names a live stack.
---

# Debug stack

## Start or resume

Find the investigation in the project's plans and results. Reuse its stack or create
one in the part's `status.md`. If the stack lives elsewhere, link it there. Give the
user its path. On resume, including after context loss, check the stack and its evidence
against the current code, inputs and running work. Preserve earlier answers across
changes of direction. A fresh stack grants no new approval.

Pin the original failure, expected behavior, reproduction and end-to-end check above the
table. Link the approved scope, constraints and holds. Start with the root alone
as **TOP**. Preserve the root until the user changes the goal or the investigation closes.

| Depth | State | Question | Exact test to run or resume |
| ---: | --- | --- | --- |
| 0 | Waiting | Why does a retry duplicate a job? | Replay a lost reply locally and count jobs. |
| 1 | **TOP** | Does the retry reuse the request ID? | Compare both IDs in the saved trace. |

Only the last row runs. The main session owns the stack. Give helpers the root goal,
current question, constraints, prior evidence and return test. Have them return findings
and blockers to the caller before pursuing another question.

## Timebox the investigation

- Read the request for a duration (`2h`, “timebox it for 90 minutes”) or a cutoff
  (“until 9 pm”). Apply it to the whole stack unless the user names a narrower scope.
  Clarify an incomplete or ambiguous timebox. If none is requested, keep any existing
  deadline and carry on without adding one.
- For timed work, run `date` at invocation. Count a duration from then. Give the deadline with
  date and time zone in the read-back and above the table. Carry it into helper briefs
  and handoffs. Pushes, retries and resumes never restart the clock. The earliest
  applicable deadline wins, including the `afk` work cutoff.
- With a deadline, report time left at checkpoints. Check the clock before pushing,
  launching or waiting. Fit the test, verification and write-up into the remaining
  time. Bound waits accordingly.
  Finish early if done. By the deadline, stop the affected work, save the evidence and
  exact next test, and report what remains open. Resume only with renewed authorization.

## Find prior work before proposing it

Before proposing or delegating research, a test or a fix, search beyond the stack's
links. Use the symptom, component, proposed change and older names. Read the matching
evidence, including failed and abandoned attempts.

- **Docs** — plans, decisions, research notes, results and linked artifacts.
- **Implementation** — current code, tests, Git history, saved runs and unfinished work.
- **Research** — for method questions, check the papers library first under its own
  instructions. Trace project research notes to the relevant papers and reference code.
  Distinguish published findings from what the project tested. Identify the unanswered
  question before starting a fresh search.

### Decide whether to reopen the question

- **Already answered** — link the answer and apply it at the parent. Skip the branch.
  Reopen only with new evidence that changes the conclusion or its scope.
- **Partial match** — compare code, inputs, conditions and measurements. State which
  difference matters to the decision. Pursue only the gap, starting from saved work.
- **No match found** — say where you looked and flag missing records. If the user
  recalls the work, use their account to trace it. Ask for the missing detail only
  when it would determine whether to repeat the work.

## Before a push, another attempt or a costly run

Read back up to the root. Update three lines under the table.

- **Known** — closest evidence and its scope, or where you searched and what was missing.
- **Test** — one hypothesis, the changed condition or missing observation and the
  smallest check that distinguishes the explanations.
- **Decision** — what to do for each outcome and how that changes the parent or root decision.

For example, different IDs send the investigation to the retry code. Identical IDs send
it to the receiver's duplicate handling. If both answers lead to the same action, take
that action if approved. Skip the diversion.

Push only a dependency that blocks the current question. Save the parent's precise
return test, mark it waiting and append one narrower **TOP**. Never push an ancestor
again. Put unrelated findings in the backlog. Update the stack before starting work.

## Isolate and fix

- Reuse matching evidence, then rescore saved outputs where possible. Explain what a
  fresh run can reveal. A repeat to measure variability needs a prediction too.
- Reproduce the failure. Trace the first divergence from expected behavior. Hold the
  baseline fixed and change one thing. When a component's impact is unclear, consider
  substituting known-good output and measuring the parent result if permitted. Keep
  that control separate from production and respect evaluation-only inputs.
- For a confirmed defect within scope, capture the failing case, fix the cause and show
  the same case passing. Add regression coverage and exercise the changed path. Reuse
  unchanged checks, broaden at integration and run required project checks before closing.
- Keep the experiment card, measurements, failures and uncertainty in the part's
  `lab-notes.md`. Follow the usual experiment, review and long-run rules. Keep acceptance criteria fixed.

## Return after each result

Before the next test, update the part's `lab-notes.md` so a fresh session can find the
work without this stack. Use a searchable heading naming the component and question.
Keep the conditions, outcome (including failures), remaining gap and what would justify
revisiting it together. Update the same entry on return. Link to it in one line below
the stack table. `decisions.md` changes only when the user says a question is settled.

- **Child answered, including a refuted cause** — pop the last row and restore its parent as
  **TOP**. Apply the saved return test immediately, using existing evidence where valid.
  Follow the result back up. Report what changed for the original failure, including
  regressions. A local improvement alone leaves the root open.
- **Inconclusive or blocked** — identify the missing evidence. Check any further attempt
  against the decision above. On a suspected loop or when stuck, consult `decide` with the
  stack, closest prior result and proposed test. Honor explicit holds.
- **No approved test can change the decision** — record the blocker and what would unblock
  it. If a parent can still act, move blocked rows to a linked note and restore that
  parent as **TOP**. Continue only approved work. Otherwise preserve the stack, mark it
  parked and report what is needed. During `afk`, continue other approved items within
  the original window.

At each checkpoint report the evidence, what it changes for the root and the next
decision. At a pause, preserve the exact resume point and link the stack in any handoff.
Close the root only when the original check passes or evidence demonstrates a specific
limit under the agreed conditions. Running out of ideas or time leaves the question open.
