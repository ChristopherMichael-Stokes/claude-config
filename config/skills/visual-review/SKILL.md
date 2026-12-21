---
name: visual-review
description: >-
  Use before planning or producing visual results, plots, renders or screenshots
  and when reviewing them. Agree on the purpose first, then the visual format.
---

# Visual results

## Before producing anything

Work through these questions with the user in order, one at a time. Use what
they have already said. Wait for agreement at each step before moving on.

1. What exactly do you want to be able to tell by looking at this, and why
   does that matter? Confirm your understanding of the observation and its
   purpose before discussing formats.
2. Which visual format makes that easiest to see? Recommend a format and
   briefly explain what the user would look at to make the judgement. Raise
   any gap in a requested format here. Wait for the user's choice before
   writing plotting code or producing even a draft.

## Agreed views

- Default to a standalone PNG page. Match the user's graphs, axes, scales,
  grouping and layout. Preserve familiar plot conventions.
- Use concise titles, labels and legends. Label both axes of each panel
  with quantity and unit where applicable. Add a note only if omitting it
  would mislead. Skip introductions, reading guides and written verdicts.
- For direct comparisons, match subjects, crops and scales unless specified
  otherwise. Follow the agreed selection rule and mark missing or failed cases.
  Include metrics, overlays or controls only when requested or needed to
  answer the question.

## Before publishing

Give `reader` the PNG itself or screenshots of each view and any report text,
plus the agreed question, why it matters and the chosen format. Withhold findings and intended
conclusions. Fix blocking issues and repeat the check or surface the disagreement.

## Checking renders during the work

A `research-mid` subagent reads the images, not the main thread: an image read in the main thread
is resent every turn after. Its brief names the image paths and the criterion each is judged
against, and asks for a per-image verdict (pass/fail, what is wrong, where in the image). The main
thread reads an image itself only when a verdict is ambiguous or contradicts the metrics.
