---
name: settle-docs
description: >-
  Turn the working notes of a settled part into its lasting docs. Use when the user says a question
  or part of the work is settled, whether or not a branch is being merged.
---

# Settle docs

Work on one part: its folder under `agent-docs/`, and its subfolders if they are settled too. If the
user hasn't said it's settled, show the answer you'd record and ask.

1. **Decide what lasts.** Read `lab-notes.md`, `status.md` and `decisions.md`. List the questions the
   work answered, with the answer to each in one sentence.
2. **Write `decisions.md`.** One entry per question, under a `###` heading that is the question. Give
   the answer, the numbers that decided it, the conditions it holds for, what is still untested and
   what not to repeat. Replace the old answer if there is one. Leave out settings, intermediate
   numbers, dates and how the work went.
3. **Update the code's own docs** where the settled answer changes how the system behaves. They never
   mention the notes, the runs or how the answer was found.
4. **Check it.** Trace every number to its run record. Check links, commands, paths and names against
   their sources. Ask before changing a verdict. Have a fresh read-only reviewer compare the result
   with the notes and name anything lost that would lead someone to repeat work.
5. **Clear up.** Delete `lab-notes.md` and `status.md` once their latest text is committed. Otherwise
   ask first. Move open questions to the parent's `status.md`. Rebuild the index with the project's
   script. If it has none, offer to copy `index_agent_docs.py` from this skill's folder and add it to
   the commit checks.
6. **Report** each question with its new answer, what was cut, and words before and after.
