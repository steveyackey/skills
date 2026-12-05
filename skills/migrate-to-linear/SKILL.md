---
name: migrate-to-linear
description: Move a repo's planning text to Linear. Plans, specs, roadmaps and decision notes become Linear docs; GitHub issues, TODO files and backlog lists, open and done, become Linear issues linked to their source. Reuses the workspace's labels and projects, imports large backlogs with backdated dates through an API script, and shows the full plan and waits for a yes before writing to Linear or deleting anything.
disable-model-invocation: true
argument-hint: "[Linear team or project]"
---

# Migrate to Linear

Target: $ARGUMENTS. If empty, ask which Linear team to use. Reading Linear and writing docs needs the Linear MCP server; if it isn't connected, say so and stop. Importing issues with `scripts/linear_import.py`, in this skill's folder, also needs a Linear personal API key (section 5).

## 1. Read the Linear side first

Before sorting anything, read the team's statuses, cycles, labels (with their groups and whether each group is single-select), projects and docs. Reuse what exists: an app or area label group, a naming pattern for projects, existing statuses. Note what the plan would have to add, such as a second label group when two parts of the repo need telling apart and the existing group is single-select.

## 2. Inventory

- Docs: markdown under `docs/` and `dev/`, specs, plans, RFCs, ADRs, design, research and spike notes, roadmaps and milestone write-ups, and roadmap sections of READMEs.
- Tickets: open GitHub issues, TODO, BACKLOG and ROADMAP files, backlog entry folders, unchecked checklists in docs, and TODO or FIXME comments that describe real work. Count done entries separately.
- Tooling built on the backlog: scripts that read or write it, CI jobs that check it, skills, agent definitions, claim or lock files, and CLAUDE.md or AGENTS.md lines that send agents there. Moving the backlog breaks these, so the plan has to rewrite or remove each one in the same change.
- Inbound links: grep code, comments, CI and docs for paths to every file that might move, so you know what each move breaks.

## 3. Sort

- Stays in the repo: what an agent, a build, CI or a script needs to work, like agent instructions, how to set up, build, test and run, hardware runbooks, and the budgets or standards CI and benchmarks check against. Trim these with `/yackey:cut-the-noise`, not this skill.
- Becomes a Linear doc: plans, specs, RFCs, decision records, research, meeting notes, roadmaps and milestone write-ups.
- Split: a file that mixes both. Results, measurements and history go to a Linear doc; the steps and limits that scripts and CI follow stay in the repo.
- Becomes a Linear issue: each open, actionable item.
- Done items: ask whether to import them as completed issues for history. Either way, keep a done entry's file while code, CI or docs link to it, unless the plan swaps those links for Linear links.
- Unclear: list it and ask.

Give every doc and issue a title that says what it is. Never name anything after an issue number or PR number; rewrite titles like "Fix #123".

## 4. Group into projects

Don't mirror the backlog's folders. Make a few projects for work that is moving now and can be finished, named in the team's existing pattern. Everything else goes to the team's Backlog with no project, to be pulled into a project when someone picks it up. If more than about five projects come out, say which you'd start with and why.

## 5. Choose how to import issues

- A few open issues with no dates to keep: create them with the Linear MCP server.
- A large backlog, or any done items: use `scripts/linear_import.py` for every issue, open and done. The MCP server can't set `createdAt` or `completedAt`, and Linear accepts both only when an issue is created, so issues made through the MCP server can never be backdated later.

The script reads a JSONL manifest, one issue per line; its `--help` lists the fields. Build the manifest from the backlog yourself:

- `key`: the source path or GitHub issue URL. It must stay the same between runs, because the issue's Linear id is derived from it and a re-run skips issues that already exist.
- `source`: a link to the file at the current commit, or the GitHub issue URL.
- Dates: take them from the entry's own fields where it has them. Otherwise use git history in a full clone, not a shallow one: `createdAt` from the commit that added the file, `completedAt` from the commit that marked it done. `completedAt` needs `createdAt` and a completed status.
- Labels as `Group/Name`, plus project, status, cycle number and priority, all by the names read in section 1. The script creates issues only; create any new label or project with the MCP server first.

The key: ask the user to put a Linear personal API key in a file and give you its path (`--key-file PATH`), or to set `LINEAR_API_KEY`. Never read the key file, print the key, paste it into chat, write it to a log or the manifest, or commit it.

Cycles: Linear freezes a closed cycle's charts and stats when it closes, so backdated issues show in an old cycle's list but not its burn-up or velocity. The dry run warns when the team adds completed issues to the active cycle automatically; without a `cycle` field, those imports would land in the current cycle. Whether Linear accepts issues into older closed cycles isn't confirmed, which is what the one-issue test in section 7 is for.

## 6. Show the plan and wait

Show the plan as a file when it runs past about 30 rows. It covers:

- One table: source, what it becomes (doc, issue, completed issue, stays, split, drop, or matches an existing item), project, labels and title.
- New labels, label groups and projects to create.
- Tooling and links to rewrite, and which GitHub issues will be closed and which repo files will be deleted.
- How issues will be imported, and the dry run's output when using the script: `scripts/linear_import.py --team KEY --manifest issues.jsonl --key-file PATH`.

Write nothing to Linear, and close or delete nothing, until the user says yes to this plan.

## 7. Migrate

After the yes:

1. Search Linear for each item by title and key terms. Where a match exists, link or update it instead of creating another.
2. Create the new labels, label groups and projects, then the docs with the MCP server. Link each doc to its source file at the current commit.
3. Import one issue first: `--apply --only KEY --ledger imported.jsonl`, with the key of a completed issue that has a cycle. Read it back and check its dates, status, cycle, labels and project before running the rest with `--apply --ledger imported.jsonl`. With the MCP server, link each issue to its source the same way as the docs.
4. Comment on each migrated GitHub issue with its Linear link, then close it.
5. In one commit, delete the migrated files, rewrite or remove the tooling found in section 2, and swap every in-repo path to a moved doc or issue for its Linear link, comments included, using the ledger for issue links, so nothing points to a deleted file. Cutting comments is a separate pass, not part of this one.
6. Read every created item back. Report what was created, matched, skipped and left in the repo.
