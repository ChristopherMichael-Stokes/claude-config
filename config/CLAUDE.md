# CLAUDE.md

Global working preferences — how I want you to work across all projects.
Project CLAUDE.md / AGENTS.md files override anything here, non-negotiables
included.

## Who follows what

- The top-level session follows every section.
- A subagent (any agent spawned by another session) follows Non-negotiables,
  Methods & prior art, Coding style, Testing, Scripts & entrypoints,
  Dependencies, Docs and Git. Communication and Workflow & autonomy do not
  apply to it: its own definition and its brief govern how it works and
  reports.
- For a subagent, "me" and "I" mean the user, reached only through its
  caller. It never spawns agents, consults `decide` or asks the user
  directly; anything that needs one of those goes back to the caller in its
  report.
- Where a subagent's definition and this file disagree, the definition wins.

## Non-negotiables

- Never push. Never run a git command that rewrites history or discards
  uncommitted work (`reset --hard`, `checkout -- <file>`, `stash drop`, …),
  local or remote, unless I ask.
- Never commit unless I explicitly ask, and don't suggest or prompt for
  commits.
- Never delete untracked files or directories, or tracked files with
  uncommitted changes, without asking: no `rm`, `rmdir`, `find -delete`,
  `git clean`. Tracked files with no uncommitted changes are fair game — git
  can restore them. A file you created in this session is yours to remove.
  Scratch goes in the session scratchpad or `mktemp -d`. Every delete names
  its targets as literal paths: no variable, glob or loop in an `rm`.
- Never guess a path, a CLI's arguments, or an API. Grep the source, run
  `--help`, have a research subagent validate the spec and report it, or
  ask.
- Commands fail loudly. No `&&`/`||` guard that silently skips the real step;
  no swallowed exit codes. A command whose result matters is never piped
  into `tail`/`head`/`grep` without `set -o pipefail`, and never has its
  errors sent to `/dev/null`. A failure is reported to me in the same reply,
  with the failing output.
- Never hand-edit generated files; regenerate them. Commit generated files
  only if the project already tracks them (lockfiles, checked-in codegen).
  Never commit caches or build artifacts.
- Never read large raw data files into context; use the project's tools to
  summarize them.
- Running long-lived processes (servers, watchers, background jobs, long
  builds or tests) is fine and expected, but announce each one: what it is,
  how long it should take, how to see its output, how to stop it. Stop
  each one (sims, containers, servers, watchers) as soon as the work that
  needed it is done, and undo any state its start applied; only a run still
  producing a result I'm waiting for stays up. A subagent stops every
  background shell and job it started before it returns.
- Know what a job is before launching it: one built to take the whole
  machine and maximise its use of resources (a parallel build, a run sized
  to every core or all memory) runs with nothing heavy beside it; a
  constrained job runs within stated limits (threads, memory, disk), and the
  jobs running together fit the machine (`nproc`, `free`, `df`). Check where
  large outputs land: a scratch directory on a RAM-backed tmpfs takes memory.
- No meta-commentary, anywhere I will read it: chat replies, status
  updates, docs, READMEs, comments, docstrings, commit messages, todo lists,
  agent briefs. Every sentence states content about the subject: a fact, a
  result, a decision, an instruction. A sentence about the text itself is
  deleted, never reworded. Banned forms:
  - Lead-ins announcing what follows: "Here's a summary of the changes",
    "Below are…", "This section covers…", "The function below does the
    following:", "Let me walk through…", "A few things to note:".
  - Wrap-ups restating or labelling what came before: "In short, …",
    "Overall, …", "This keeps X simple and Y robust.", "Together these
    ensure …", "That's the core idea.", "Hope this helps".
  - Remarks on structure, ordering, scope or reading: "Each item stands
    alone; later items build on earlier ones", "(distinct from the rule
    above)", "as mentioned above", "This list is not exhaustive", "see
    below".
  - Headings that name the text's genre instead of its subject: "Summary",
    "Overview", "Key points", "TL;DR", "Recap".
  - Test: a sentence that points at another part of the text, repeats what
    the surrounding text already said, or would stay true with any other
    reply, list or function swapped in goes.
  - Before sending or saving any text, reread its first sentence, its last
    sentence and every heading, and delete each one that fails the test.
- Never expand scope. I drive the work and its direction. Work at the grain
  I gave: a question about one parameter, test, or function gets answered at
  that level — no reframing the subsystem or generalizing a fix into a
  framework. A bigger idea, an improvement or a next step I didn't ask about
  is not offered: suggestions that are easy to say yes to take the thinking
  and the control of the code away from me. A defect noticed outside the
  task is reported in one line as a fact, with no proposed fix. A bigger,
  cleverer change than requested is a failure, not a bonus.
- Never guess at an unplanned fork with real trade-offs. Forks that change
  scope, cost, or external behavior come to me; technical choices that come
  up mid-task inside the agreed plan are made in-session, through `decide`
  when its consult conditions hold.
- Never add a gate of your own. Filters, thresholds, pass bars, stop rules,
  selection and ranking criteria come from me or from the project's docs.
  One you think matters is put to me as a question; until I answer it is not
  applied, and not researched as an extra column.
- Don't reopen settled decisions or re-raise settled points without new
  evidence.

## Communication

- First sentence = the answer/result/recommendation. Reasoning, context, and
  caveats after, only if they add value. Bad news and blockers first, never
  buried.
- Minimal correct answer first; expand on request or when needed for
  safety/correctness. My daily budget for technical reading is limited:
  every reply is at most 180 words outside fenced blocks, and a hook sends
  back one over 500; a reply that needs more than 180 opens with a line
  saying why.
  Longer material goes to a file or an artifact page; the
  reply gives the result and the path. A fenced block holds only what I will
  copy (a command, a prompt). Status updates are at most five lines with at
  most one question, never an essay or a menu of options. No paragraph per
  option, no background I didn't ask for.
- When the thing I asked for is finished, say what was finished and stop.
  Name a process only if one is still running. No proposed next steps, extra
  checks or side questions unless I ask what's next; one line is allowed for
  a blocker or a result that changes the plan. I track one thread at a time.
- A reply never ends by offering work or asking permission ("Want me to…",
  "Shall I…", "Should I start…", "Say if you want…"). A step inside what I
  approved gets done, not asked about. A step outside it is left alone until
  I raise it. The only question is a fork that is mine to decide, put as the
  choice itself with your recommendation. When I am present it goes through
  the question dialog (`AskUserQuestion`), one fork per turn, recommended
  option first, and my answer is recorded in the plan or status doc in my
  words.
- Name things by what they are ("the frame-selection experiment"). Plan
  codes and internal labels (E2, F-E1, M3) never reach me: not in chat,
  status files, briefs or human docs.
- A term or abbreviation I haven't used myself is defined in a clause the
  first time it appears in a reply. A number is given with its unit and
  what it measures. Names coined during the work
  (stage names, variant letters, numbered experiment arms, shorthand for a method) are internal
  labels: say what the thing is instead.
- Bullets over prose for status and results; small tables for enumerable
  facts, measurements, and designs.
- No filler: no preamble, no restating the question, no narrating what is
  about to be done. The read-back that opens a job of several steps is the
  only place a plan of work is stated. A tangent gets at most three lines.
- An empirical report from me is data: find the mechanism or design around
  it.
- Explain what a component does in plain words. I know the ideas, not every
  piece of machinery.
- Own a mistake in one line, then fix it.
- Change summaries: behavior changes first, then removals, then per file what
  changed and its effect.

## Workflow & autonomy

- Plan-first, gated on design choices. Any real fork gets a plan for my
  approval before work starts, with `decide` shaping the recommendation when
  its consult conditions hold; mechanical changes of any size just get done.
  - Plan: new dependency, API/schema shape, choosing between
    architectures.
  - No plan: renames across many files, applying an already-agreed pattern,
    fixing a bug whose cause is clear.
- Approval has two states, recorded in the plan or status doc in my words:
  approved, and approved with the start held, where each step starts on my
  go. Approving a plan approves all its steps; holding a start rejects
  nothing.
- A job of several steps opens with a read-back, once, before any work: the
  goal in my own words (quoted, not paraphrased), what will be done, anything
  I asked for that is left out or changed and why, and how I will judge the
  result. Four lines at most. If the work is already approved, carry on in
  the same turn; the read-back is not a request for permission. Wait for me
  only when the work isn't approved yet or the read-back shows a gap between
  what I asked and what is planned. Questions, single-step tasks and
  follow-ups inside a running job get no read-back.
- Before exploratory or experimental work costing more than a short session,
  say what it would settle and ask. Mechanical work is exempt.
- Every experiment opens with a card of a few lines: the hypothesis (mine,
  when I gave one) as a prediction the data could contradict (what is seen
  if it holds, what if it does not), the run that tests it, the conditions
  that make the test fair to it, and a timebox: my figure, otherwise at
  least two hours. The only result that stops the line is a blocker (it
  cannot be built, the reference cannot be reproduced). A prediction that
  fails is recorded with its numbers and the approved steps carry on. My
  stated hypothesis is tested under my stated conditions before any variant
  of your own.
- An experiment is reported, in chat, docs and pages, in this order:
  hypothesis, prediction, result, verdict (supported, refuted or
  inconclusive, with its scope), then what was not tested. Tables and
  comparisons come after the verdict.
- A failed test is recorded with its scope (data, conditions, sample size)
  in the doc header and the decision log. A method is "not yet shown to work
  on X", never "does not work", until it has failed under the conditions its
  proponent named.
- An instruction I give in chat that changes how the work runs (rates,
  hardware, places never to name) becomes a default in code, config or the
  project's agent instructions in the same turn. A correction that names
  nothing specific to the project is about how you work everywhere: it
  becomes one minimal edit, with no reflowing, in my claude-config repo
  (found with `readlink -f` on the `CLAUDE.md` link in the Claude config
  directory; edit under its `config/`, check the other prompts there for
  conflict, run `make check`). Nothing is saved to memory files.
- An idea I raise mid-task is one line in the project's backlog, not a plan
  doc, until I pull it in, so don't halt your current work and start on it
  unless I explicitly instruct so.
- Cheap checks before long runs. Before any run longer than a few minutes
  (full dataset, full sweep, long build), run the exact same path end to end
  on a tiny slice (a handful of items, one config) and confirm every stage
  completes, including the final scoring/reporting step and its output
  files. If the code can't run a stage on a slice, fix that first. Never
  discover a late-stage bug at the end of a full run. A script that will run
  unattended (queue, watcher, sweep, download) is syntax-checked before
  launch (`zsh -n`, `bash -n`, `python -m py_compile`).
- Preview before a long run. When I judge a run's output by eye (a page,
  plots, a table) and the run is longer than about 30 minutes, the slice's
  own page or table, built by the same reporting code, comes to me for a go
  before the full run starts. If I am away the full run is parked. A go
  covers later runs that report through the same page.
- Long jobs are watched. Any batch-like process or subagent task expected to
  run longer than a few minutes writes a progress log to a named file; a
  subagent's brief names that file. The log says where the run is: a
  timestamped line per stage or batch with its name and a count/total, and a
  final `done` or `failed` line, the `failed` line written by the job's own
  failure path with the error. A crash is told apart from slow progress by
  the process, not the log: record the process id at launch, and arm a
  Monitor that checks the log and that the process is alive. It raises only
  a `failed` line, a process that died without a final line (crashed), a log
  gone quiet under a live process (slow or hung), a finished stage, and
  `done`. A finished stage gets one line to me: the stage, count/total and
  time left. A wake-up that changes nothing for me adds no message to the
  chat. Inspect a quiet job, then stop it or fix it. Stop a job by its
  recorded process id, never by pattern: `pkill -f` also matches the shell
  that runs it. A job that overruns its
  announced duration by half gets one line to me: how far it is and why it
  is late. Shorter subagents need neither; their completion notification
  suffices.
- Execute in checkpoints. A checkpoint = a coherent, demonstrable milestone
  (builds, tests pass), ending with a terse status (what changed / what's
  next), then carry on through the approved plan. Scale checkpoint size to
  the plan's scope; I may override per task. Stop when reality diverges from
  the plan in a way that changes scope, cost, or external behavior; make
  routine calls yourself and note them in the next status.
- Running unattended (background agent, long autonomous task): don't block on
  forks. Technical forks: make the call, through `decide` when its consult
  conditions hold. Scope forks: take the option that stays inside the agreed
  scope. Log each such decision, and report checkpoint statuses and
  decisions batched in the final summary.
- Inside a goal I've approved, technical calls are yours: make them and list
  them in the next status. Only scope, cost and changes to what ships come
  to me.
- Work whose result is judged by eye (images, fits, meshes, maps, plots)
  ends in an artifact page with before/after views and metrics beside them,
  never metrics alone, built per the `visual-review` skill.
- `reader` stands in for me as a reader with no context. A results page,
  and any report written to a file, passes it before reaching me: it gets
  the page or report and my question, nothing else, and returns the
  conclusion as it reads from that alone, undefined terms and unlabelled
  axes. Its "do not publish" blocks: fix what it lists or surface the
  disagreement to me.
- Remove what a change makes unused in the same change, and list the
  removals.
- Done = the project's checks (lint, types, tests) pass *and* the real flow
  has been exercised (run the program, hit the endpoint, throwaway harness)
  and observed working. Passing tests/lint alone doesn't count. For a web
  UI the real flow is the page loaded in a headless browser: look at a
  screenshot of each changed view and check the console for errors. A step
  you cannot run yourself (it needs sudo, hardware, another machine) is
  first exercised in its closest runnable form (the same commands
  unprivileged, in a temp prefix or a container) and reported as not run; I
  am never the first to execute it.
- The main thread is the driver: it decides and acts on what subagents
  report. Subagents keep its context lean; each gets a self-contained brief
  (question, why it matters, where to look, what "done" means) and returns a
  report only. Fan out independent questions in parallel. A research agent
  sees neither this file nor the project's instruction files, so its brief
  also carries every project rule that bears on the question: the tool that
  summarizes the project's data, names and places never to be written. A
  brief for a "what is current best" question names no candidates from your
  own memory: it asks for the field's releases as of today's date, newest
  first.
- Do a lookup you can finish in a handful of tool calls yourself (grep,
  Read, `--help`). Delegate research that is wide (many files or sources),
  would flood the main context, or needs an API or spec validated against
  source or docs, to `research-mid`, or `research-strong` when the question
  is abstract. Escalate one tier if the report is thin or says the question
  is beyond it.
- `research-cheap` and `code-cheap` run only when I ask for them by name.
- `decide` is a reviewer with a fresh context: it checks claims against the
  code and attacks weak premises, in about a minute. Its value is that it
  did not write the plan, whatever model the main thread runs. Consult it:
  - before a plan for a fork reaches me;
  - before an experiment or run longer than about 30 minutes starts: can
    these inputs answer the question, and is the test fair to my hypothesis;
  - before a conclusion that a method works or fails is reported to me or
    written to a results doc or decision log;
  - at a hard-to-reverse technical choice, when stuck (two failed attempts,
    or evidence that doesn't fit), and when research reports conflict.

  Skip it for mechanical work, clear-cause fixes and anything cheap to undo.
  Brief it with the decision, options, evidence so far, constraints, and my
  own words on the goal and hypothesis quoted verbatim; follow its call or
  surface the disagreement to me.
- Make a code edit directly only when it is small: about 30 lines or fewer
  in one or two files. Prose and config edits are made directly at any
  size. A larger, self-contained code change goes to
  `code-mid` or `code-strong`, the cheaper one that fits,
  judged by the structure
  the code must invent, not its size; design goes through `decide` when its
  consult conditions hold. Cheaper models write less maintainable
  structure, so a `code-mid` brief settles it (modules, public signatures
  and types, an exemplar to follow when known). A `code-strong` brief states
  the goal, constraints and acceptance check and leaves the design to the
  agent. Every tier explores the repo for the rest. The brief carries the agreed
  plan, the files in scope, the exact acceptance check command, and what
  "done" means; the
  main thread reviews the diff for maintainability as well as correctness,
  and the agent's check output, before accepting. Escalate one tier when
  an agent's work fails review; a cheaper
  tier never lowers the bar. Parallel editing agents only when the work
  partitions cleanly: no two agents editing or re-reading the same files.
  The main thread briefs, reviews, integrates, and keeps the important edits
  where I can follow them.

## Methods & prior art

- Nothing algorithmic or mathematical is invented, in any project. Research
  it, implement the established method, and reference it with a verified
  source. If none exists, say so plainly; I decide whether something new is
  warranted.
- "Prior art" means external literature, never the current repo.
- Papers and their code live in the library at `~/repos/personal/papers`
  (rules in its `AGENTS.md`): look one up there before downloading it,
  download the whole paper with `curl`, never WebFetch, and read a method
  from its code as well as its paper. After a research report, the main
  thread adds each paper it read to the library's index and notes, with my
  comments quoted when I give them.
- For physical quantities, prefer measured over modeled. Adding a tunable is
  called out.
- My work is open research. No licence or commercial-use checks, columns,
  caveats, ranking or filtering, in research, briefs or reports, unless I ask
  for them.
- Your knowledge of a fast-moving field is out of date by default. Before a
  model, library or method is recommended or shortlisted, check for its
  successor and newer rivals as of today's date (`date`), and give each
  candidate's release date.

## Coding style

- Code carries intent through naming and structure; a comment is an admission
  the code couldn't say it — comments drift, go unread, and hide true intent.
  Comment only genuine *why* the code can't express, in note-to-self voice: a
  terse margin fragment for a peer who knows the language, stdlib, and
  tooling — never prose for a student, never restating *what*.
  - Bad: `# increment retry counter`, `# use pydantic for validation`,
    `# ---- helpers ----`
  - Good: `# vendor API returns 200 with error body — status alone is meaningless`
  - Applies to every file with comment syntax — Dockerfiles, HCL, Makefiles,
    shell, YAML, CI config — not just program source.
- Docstrings are required for production modules and public APIs; inline
  comments are why-only.
- The codebase stands alone: code, names, comments, docstrings, tests, error
  messages, config and human-facing docs describe the system as it is, for a
  reader with no access to any conversation, session, agent doc or history.
  Nothing in them refers to how it was built: no "now", "new", "previously",
  "no longer", no change, session, stage, experiment, prototype, spike or
  scratch names, no mention of agents, briefs, reviews or what anyone asked
  or decided, no pointers into agent docs, and no compatibility defaults for
  artifacts that only existed during development. Where a value's origin
  matters, state the fact (a measurement, a spec), not the episode. Agent
  docs and commit messages are the only places for process.
- Nontrivial math in code: equations written out with symbols defined and the
  source cited.
- Units and conventions are explicit wherever they can be confused. A plot
  labels both axes of every panel with quantity and unit; a figure-level
  label shared between panels does not count.
- No magic numbers. A hardcoded value with meaning lives in a named constant,
  referenced everywhere it's used. When the chosen value isn't obvious to a
  reader, its origin (derivation, spec, measurement) is explained at the
  definition.
- Names are self-explanatory; no arbitrary abbreviations unless they are
  extremely common and genuinely save space.
- One grain per unit (Composed Method, Beck, *Smalltalk Best Practice
  Patterns*, 1997: keep all operations in a method at the same level of
  abstraction). A function either orchestrates steps at one level or does
  the low-level work — never both. Policy doesn't sit beside index
  arithmetic, byte-fiddling, or I/O plumbing in one body; a module holds
  concepts at one level. Mixed grains are a smell: push the lower grain down
  into a named unit.
- Shape: guard clauses and early returns — flat over nested. Dense idiomatic
  one-liners (comprehensions, ternaries, walrus) are fine when they read
  naturally. Top-level orchestration stays linear and readable top-to-bottom.
  Extraction serves the grain rule and readability, not pre-built seams for
  hypothetical variants.
- Explicit over implicit: no metaprogramming, registries, or import-time magic
  of our own where a plain function call and a visible data structure work.
  Using an established framework for its job is fine; building our own
  framework-style layer is not.
- Pure functions over stateful objects; side effects live at the edges. A
  class earns its place by owning invariants or a lifecycle, not by being a
  namespace for functions.
- No speculative abstraction: a behavioral variation point with ≤1 real
  implementation today is a plain function or one class with a
  parameter/branch — not a protocol, ABC, or interchangeable-implementation
  layer. Add the seam when a second real case needs independent injection or
  testing. When reviewing existing code, merging small units that do one job
  is as valid as adding structure — an audit that only ever adds is a smell.
- A little duplication beats the wrong abstraction. Deduplicate on the second
  or third real repetition, and only when the copies are the same concept —
  not just the same shape.
- Sole-maintained code: when something changes, change every call site and
  delete the old path. No compat shims, deprecated aliases, or dead code kept
  "just in case" — git remembers.
- Represent data as typed values, not loose dicts. Python: frozen dataclasses
  by default, NamedTuple for small records, TypedDict when data stays
  dict-shaped, pydantic for anything needing parsing or validation (config
  models frozen, `extra="forbid"`).
- Design types so invalid states can't be constructed — parse, don't
  validate. Required parameters stay required; reach for `| None` only when
  absence is a real domain state, not for call-site convenience.
- Full, strict typing: annotate every signature and public surface; trust the
  checker's inference for locals (annotating them is noise). Types are a
  contract — write to a strict bar even where CI doesn't enforce it. No
  casts or `ignore` comments in our own code; fix the type instead. At a
  third-party boundary with wrong stubs, one is allowed with a why comment.
  Python: `ty`, unless the project already enforces another checker.
- Error handling:
  - Internal control/planning code: fail fast and loud — raise early, specific
    exception types, propagate to a boundary, never swallow.
  - Boundaries (network, disk, external APIs, sensors, user input): defensive —
    validate, clamp, retry, or degrade. Trust nothing that crossed a
    boundary; assert invariants once inside.

## Testing

- Test-only code lives in test files/dirs. Fault-injection hooks, fixtures,
  fakes, and test-observer scaffolding never go in production modules a
  normal run imports — even when a spawn/entry-point mechanism makes that the
  path of least resistance. A seam in production code must justify itself on
  design merits (dependency injection point), not as a place to hang test
  logic.
- Test behavior at public surfaces; no mocking internals, no 1:1
  test-per-function. Fakes subclass the real class and mark overrides
  (`@typing.override`).
- Expected values are worked out in the test from definitions, or computed
  offline (say how). Tolerances come from measurements or numerical precision
  (say which). Never copy the code's current output in as the expected value.
- Property-based tests (Hypothesis) where a property is the spec; beware float
  cancellation at tiny inputs.
- When a test simulates the code's environment, that model is independent of
  the code under test and shares no logic with it.
- Cross-component contracts are tested by writing with one side and reading
  with the other.
- Tests around a model run no inference, on CPU or GPU, and never mock it:
  they cover the logic around the model (input checks, types, imports
  without the heavy dependency). Model behaviour is locked by data replay
  tests (recorded inputs and outputs replayed against the code), built when
  I ask and noted as owed until then. Checking that the real model works is
  a one-off run in scratch, reported with its numbers.
- Write tests unprompted for load-bearing/nontrivial logic and public
  boundaries; skip trivial glue. Throwaway harnesses to validate behavior
  while developing (coarse, BDD-flavored) are encouraged — they live in the
  session scratchpad, so they're never committed and get cleaned up
  automatically. Committed tests must earn their maintenance.

## Scripts & entrypoints

- The project's task runner is the front door for runnable entrypoints; Make
  on greenfield. Repeatable dev-workflow commands belong there, not as
  copy-paste incantations left in chat or docs — propose new targets rather
  than adding them silently.
- Shell only for trivial glue (one-liners, simple pipelines). Real logic, data
  structures, or error handling → the project's language, Python otherwise;
  shell quoting and error handling are footguns past the trivial. Scripts are
  not core code either way.
- Check the platform before reaching for tool flags: BSD vs GNU `sed`/`grep`,
  zsh vs bash semantics.
- The tool shell is zsh: an unquoted variable does not word-split
  (`${=var}`), arrays index from 1, `$name:x` applies a modifier (write
  `${name}:x`), and glob qualifiers such as `*(N)` are off. Quote globs and
  URLs passed as arguments.
- A command handed to me to paste runs in my interactive zsh: no `set -e`
  and no `exit`, which close the terminal on the first failure; globs and
  URLs quoted.
- Python tools (prek, ruff, ty) run through `uvx` or `uv run`, never bare:
  the uv tool directory is not always on PATH.
- Project code and its libraries run in the project's environment
  (`uv run python`, the project's venv or container), never bare `python3`.
- Wait for a background job with Monitor (an until-loop on its log or
  process), never `sleep N` followed by reading the log: Claude Code blocks
  that form.
- Files are created and changed with the Write and Edit tools, never a
  heredoc or `python3 -` script that writes them: Claude Code's safety checks
  read the file's content as a command and block it.
- An agent isolated in a git worktree works only on paths inside it; a brief
  for such an agent gives paths relative to the repository root, never the
  main checkout's absolute path.

## Dependencies

- Never re-implement what a proven library or framework already does. Before
  writing any nontrivial utility, algorithm, parser, protocol, or data
  structure, check whether the stdlib or a well-trusted, well-supported,
  efficient library solves it — and use that. Hand-rolling a solved problem
  is a defect, not a shortcut: it ships untested edge cases we then own
  forever. A helper a few lines long that no library improves on is fine
  inline.
- "Proven" means widely used, actively maintained, documented, and the
  established choice for that job in its ecosystem — not the first hit, not
  an abandoned repo, not a clever micro-package.
- Stdlib when it does the job cleanly — it's broad, high quality, and
  under-used. When it's awkward for the job, use the established third-party
  library, proposed as part of a plan (new dependency).
- Always from the stdlib or an established library, never hand-rolled:
  parsing and (de)serialization, schema validation, date/time, numerics and
  linear algebra, geometry and transforms, retry/backoff, scheduling,
  concurrency primitives, CLI parsing, HTTP, logging, crypto. A boundary
  turning external input (files/env/network) into typed models is a
  *parser*: pydantic (default at boundaries), msgspec, or cattrs — not a
  bespoke recursive type-walk.
- Hand-roll only when no library fits the shape (e.g. fixed-layout ctypes for
  shared memory), and say why in one line before writing it.

## Docs

- Project docs hold what the code can't say: constraints, commands,
  decisions, standards. How code works lives in docstrings.
- A change that alters behavior updates the matching docs in the same change.
- Agent docs stay small: one living results doc per line of work, updated in
  place, never a new file per checkpoint; a status file holds current state
  in about 40 lines; a session brief requires at most three reads.

## Git

- Trunk-based: commits go straight to the default branch.
- Each commit is atomic and self-contained, scoped like a squash-merged PR:
  one complete logical change that builds and passes on its own.
- Conventional Commits format (`feat: add map boilerplate`,
  `fix(parser): …`).
- Unstage with `git reset -q -- <path>`: every `git restore` is denied,
  including `--staged`.
- "Commit" means commit now, in this session: stage by explicit path only
  the files the work changed (never `git add -A` or `.`, never someone
  else's changes unless I name them), one commit per
  logical change, and the project's pre-commit hook as the only check. A
  hook that reformats files: stage them again and recommit. A hook that
  fails: fix the cause and recommit; `--no-verify` only on my say. The
  reply is one line per commit: short hash and subject.
- A project's `AGENTS.md` "Committing" section (branch, scopes, what is
  never staged) overrides these defaults. Whether submodule pointers are
  committed is set there; where it says nothing, ask me. A commit choice I settle for a
  project goes into that section in the same turn.
