---
name: human-overview
description: >-
  Add the human overview section and a one-page project map to a repo. Runs only when the user types
  /human-overview.
disable-model-invocation: true
---

# Human overview

1. Read the project's `AGENTS.md`, `CLAUDE.md` and architecture docs. If the section is already
   there, report differences from the text below and stop.
2. Find the doc that already describes the architecture and use it for the map. Create
   `ARCHITECTURE.md` only if there is none.
3. Draft the map from the code on one page: the parts, how data flows, and the commands to run, test
   and debug each part by hand. Run each command once. In a new project, take the parts from the user.
4. Show the section, the map and any project rule that conflicts with them. Write nothing until the
   user approves.

Add this section to the project's `AGENTS.md`.

```markdown
## Human overview

The maintainer keeps the whole of this project in their head and can work on it
without an agent.

**Building**

- Before writing code, show the design: the parts and their signatures, how data
  moves between them, what was rejected and why, and what could break. Wait for
  a go. Mechanical changes are exempt.
- Make one commit-sized change at a time. Then walk through the diff in reading
  order: what each part does, why, and the part you are least sure of.
- Keep the one-page map current in the same change: the parts, how data flows,
  and the commands to run, test and debug each part by hand.

**Exploring**

- When asked to explore, work hands-off in a scratch worktree. Never merge it.
- Return with what was learned, what beat the current design on the same input,
  and a proposed design. Build the chosen design through the steps above.
  Replacing the current design is fine.
```
