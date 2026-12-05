---
name: audit
description: Audit a repo's agent-facing text (CLAUDE.md, AGENTS.md, skills, rules, spec docs), turn what can be enforced into lints, types and tests, then run a blinded ablation eval and keep only the text that measurably helps.
disable-model-invocation: true
argument-hint: "[path or scope]"
---

# Audit agent-facing text

Adapted from Lauren's (@poteto) prompt: https://x.com/poteto/status/2128595523787431957

Scope: $ARGUMENTS, or the whole repo if empty.

## 1. Inventory

List every agent-facing file (CLAUDE.md, AGENTS.md, `.claude/`, cursor rules, skills, architecture and spec docs, notes files) with its byte size. Classify each claim:

- Restates code, types or config: delete.
- Mechanically enforceable: turn it into a lint, compiler check, typed API or test, then delete the prose.
- Judgment no check can catch: keep only if short.

Also delete, with nothing in their place:

- Lines that force a workflow choice, like "push to main". That's the user's call each time.
- Code comments that only restate the code.

## 2. Prune and enforce

Land the checks first, then delete the prose they replace. Shrink root instructions to what checks can't catch.

If agents commit without validating, add a pre-commit gate on changed files only: format, lint, vet or typecheck, and tests for touched files or packages (for example `vitest related`). Keep it to seconds. The full suite runs in CI. Every PR must be green, not every commit.

## 3. Blinded ablation

Before running anything, commit the plan as a file (pre-registration):

- 1 to 2 real tasks from this repo, each with an objective rubric and stress tests.
- The prune rule, for example: drop the larger text set unless its median beats the smaller one by at least 2 points.

Run 3 fresh, isolated replicates per condition (a new worktree and session per run), on clean commits that differ only in the text under test:

- A: full current instructions and skills
- B: domain-only instructions
- C: minimal root instructions, no skills or extra docs

Audit each transcript for leaks: which files the agent actually opened, versus only had in its system prompt.

Grade blind: strip branch names, SHAs and notes, and give a separate judge model only the diffs and built artifacts, alongside automated probe tests.

## 4. Report and delete

Report the scorecard, which docs and skills were never opened, and where extra text helped or hurt. Delete everything that fails the prune rule. Turn recurring failure modes into tests or lints, not new prose.
