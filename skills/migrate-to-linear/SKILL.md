---
name: migrate-to-linear
description: Move a repo's planning text to Linear. Plans, specs and decision notes become Linear docs; GitHub issues, TODO files and backlog lists become Linear issues linked to their source. Shows the full plan and waits for a yes before writing to Linear or deleting anything.
disable-model-invocation: true
argument-hint: "[Linear team or project]"
---

# Migrate to Linear

Target: $ARGUMENTS. If empty, ask which Linear team and project to use. This needs the Linear MCP server; if it isn't connected, say so and stop.

## 1. Inventory

- Docs: markdown under `docs/`, specs, plans, RFCs, ADRs, design and decision notes, research notes, roadmap sections of READMEs.
- Tickets: open GitHub issues, TODO, BACKLOG and ROADMAP files, unchecked checklists in docs, and TODO or FIXME comments that describe real work.

## 2. Sort

- Stays in the repo: what an agent or a build needs to work here, like agent instructions and how to set up, build, test and run. Trim these with `/yackey:cut-the-noise`, not this skill.
- Becomes a Linear doc: plans, specs, RFCs, decision records, research and meeting notes.
- Becomes a Linear issue: each actionable item. Drop items that are already done.
- Unclear: list it and ask.

Give every doc and issue a title that says what it is. Never name anything after an issue number; rewrite titles like "Fix #123".

## 3. Find duplicates

Search Linear for each item by title and key terms. Where a match exists, link or update it instead of creating another.

## 4. Show the plan and wait

Show one table: source (file path or GitHub issue), what it becomes (doc, issue, stays, drop, or matches an existing item), target team or project, and title. List which GitHub issues will be closed and which repo files and comments will be deleted.

Write nothing to Linear, and close or delete nothing, until the user says yes to this plan.

## 5. Migrate

After the yes:

1. Create the docs and issues. Link each back to its source: the file path at the current commit, or the GitHub issue URL. Carry over labels, assignees and priority where Linear has a match.
2. Comment on each migrated GitHub issue with its Linear link, then close it.
3. Delete the migrated files and comments in one commit, and fix links that pointed to them.
4. Read every created item back. Report what was created, matched, skipped and left in the repo.
