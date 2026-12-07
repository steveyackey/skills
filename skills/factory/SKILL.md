---
name: factory
description: Take a Linear ticket or project from spec to merged PR with background agents. A Builder agent writes outcomes, then tests, then code, and opens a PR; a fresh Reviewer agent each round reviews and validates it, and findings loop back to the Builder before merge. Use when asked to build, implement, ship, finish or burn down a Linear ticket or project end to end (for example "build YAC-123", "run factory on YAC-532", "burn down the scoot project"), or when told to use factory. Not for quick edits, questions, or work with no Linear ticket.
argument-hint: <Linear issue ID/URL | project name/ID> [extra guidance]
---

# /factory

Hand a Linear ticket (or project) to a background build→review→merge pipeline. The main thread only dispatches and relays; it never does the build itself, so the user can keep talking, reprioritize, or start another factory run.

## When an agent invokes this

The user can run `/yackey:factory`, and agents can invoke it too. Either way the arguments are the target and any extra guidance; if an agent invokes it with no target, take the Linear ticket or project from the task it was given, and ask only if that's ambiguous.

- **You can start background agents** (you have the `Agent` tool): you are the main thread below. Run the whole pipeline.
- **You can't** (you are a subagent without the `Agent` tool): you can't keep a fresh Reviewer independent of yourself, so don't play both roles. Do the Builder's work yourself by following the Builder prompt with your own worktree, stop at its final report, and end that report by asking your caller to run Step 4 onward from this skill: a fresh Reviewer, the review loop, and the merge.
- **No `AskUserQuestion`** (for example a thread or headless session): ask the user in whatever way you normally reach them, and wait for the answer where this skill says to ask.

## Roles

| Role | Agent | Lifetime |
|---|---|---|
| **Builder** | `general-purpose`, `run_in_background: true`, own `git worktree` in the target repo | One agent for the whole run. Keeps context across review rounds (resume via `SendMessage`). |
| **Reviewer** | Fresh `general-purpose`, `run_in_background: true`, new each round | Never sees the Builder's reasoning, only the ticket + diff. This is the point: no shared blind spots. |
| **Main thread** | You | Dispatch, relay, report. Don't poll — you are re-invoked when agents finish. |

## Step 1 — Resolve the target (main thread, quick)

- Parse `$ARGUMENTS`: an issue ID/URL (`ENG-123`) is a ticket; anything else is tried as a project (`get_project`).
- **Project** → `list_issues` for it, drop done/cancelled, and propose an order. Ask the user which to run (one Builder per ticket; independent tickets may run in parallel, each in its own worktree; dependent ones run sequentially). Don't fan out silently.
- **Ticket** → proceed. Don't pre-read the whole thing yourself; the Builder fetches it.
- Only ask the user a question here if the target is ambiguous. Otherwise start.

## Step 2 — Resolve the repo (don't assume cwd)

The run may start outside a git repo or in an unrelated one. Determine `<REPO>` as an absolute path:
1. If cwd is inside a git repo and the ticket plausibly belongs to it, use that repo's toplevel.
2. Otherwise map the Linear team/project/labels/description to one of the user's local repos, using any repo index their CLAUDE.md or memory points to. Confirm with `git -C <REPO> rev-parse --show-toplevel`.
3. If it's ambiguous, ask the user which repo (one `AskUserQuestion`). Never guess between repos.
Read `<REPO>/CLAUDE.md` is the Builder's job; just pass the path.

## Step 3 — Spawn the Builder

Call `Agent` with `subagent_type: "general-purpose"`, `run_in_background: true`, `description: "factory build <ID>"` (do NOT use `isolation: "worktree"` — it isolates the session's repo, which may not be the target repo; the Builder makes its own worktree in `<REPO>`), and the prompt below with `<TARGET>`, `<EXTRA>`, and `<REPO>` filled in. Tell the user it's running and what the ticket is, then stop — don't wait.

### Builder prompt

```
You are the Builder in a factory run for Linear <TARGET>. Extra guidance from the user: <EXTRA or "none">.
Repo: <REPO cwd>. You own this ticket end to end until it is merged.

Follow the repo's CLAUDE.md exactly (stack, validation rules, conventions). First create your own worktree from fresh main: `git -C <REPO> fetch origin && git -C <REPO> worktree add <REPO>/../<repo>-wt-<ID> -b factory/<ID>-<slug> origin/main`, and work ONLY inside it (cd there for every command; never edit <REPO> itself). Never commit to main. Remove the worktree after merge.

## Phase 1 — Understand
1. Fetch the ticket with the Linear tools (get_issue, list_comments, extract_images for screenshots; for a project, get_project + its issues). Read linked docs/attachments.
2. Read the code the ticket touches. Skim the user's and this repo's memory or decision notes for relevant prior decisions.
3. If the ticket is genuinely underspecified in a way that changes what you'd build, STOP and return a "NEEDS INPUT" report with specific questions (do not guess on product decisions). Otherwise decide and proceed.

## Phase 2 — Plan (write before coding)
Post this as a Linear comment on the ticket AND keep it for your final report:
- **Desired outcomes**: every observable behavior the ticket needs, no more, written as user/system-visible facts ("When X, Y happens"), independent of implementation. These are the contract. Include at least one negative/edge outcome.
- **Approach**: the chosen design in a short paragraph, plus the main alternative you rejected and why.
- **Risks to watch**: data migrations, auth/permissions, money/rounding, irreversible actions, perf, backwards compat, anything hard to test. For each, say how you'll mitigate or verify it.
- **Out of scope**: what you are deliberately not doing.
Move the issue to "In Progress" (check list_issue_statuses for the team's name) and assign it to the user if unassigned.

## Phase 3 — Tests from outcomes, then build
1. Write tests FROM THE OUTCOMES, not from the code you plan to write. Each outcome maps to at least one test; name tests after the outcome. Run them and confirm they fail for the right reason (red). Do not look at, or shape tests around, an implementation first.
2. Implement the smallest thing that makes them green. Then refactor.
3. If you discover during the build that an outcome was wrong, change the outcome explicitly (note it in the PR), then the test — never quietly bend a test to fit the code.
4. Run ALL repo validation (lint, typecheck, unit, build, codegen checks as the repo requires). Everything must pass before you open the PR.
5. Frontend/UI changes (mandatory proof): validate with the agent-browser skill, covering each outcome that is visible in the UI (and mobile width). Take a screenshot per outcome/state and attach each to the Linear issue (upload with prepare_file_upload, then embed it in a comment) or to the PR, labelled with its outcome. No UI proof = not done. If a live server can't stay up in this sandbox, say so, verify in-process, and post whatever you can (e.g. rendered build) — never skip silently.

## Phase 4 — Open the PR
Commit in small logical commits, push the branch, open a PR with `gh pr create`. The PR body must contain: the ticket link, the Desired outcomes list with the test that covers each, the approach, risks + how each was handled, the screenshots (UI changes) labelled by outcome, or a pointer to them on the Linear issue, and "How to validate" steps a reviewer can follow (URLs, seed data, commands). Link the PR on the Linear issue and move it to "In Review" (check list_issue_statuses for the team's exact names).

## Efficiency (mandatory — wall-clock and tokens both count)
- **Red-team before the PR (five minutes).** For every guard or condition keyed on two independent switches (feature × option, input class × platform, order A × order B), write the full matrix and pin every cell; a guard covering one direction is unfinished. If user-visible behaviour changes, search the docs and site for the old wording and update every sentence, not just the pages you edited. For a race, name the exact interleaving and test it, plus the benign order. Sweep the consumers of every changed function, field and example.
- **Freeze the diff before validating.** Make the last edit, then start the one validation run. Never start a build between two edits.
- **Never poll.** Background commands notify on completion. Make one status check per wake-up and end the turn; no `sleep`/`tail` loops, no duplicate waiters.
- **Long output goes to a file.** Read the summary line, not the log tail; prefer machine-readable output (`--json | jq`) over dumps.
- **Cheap probes.** Use the cheapest probe the repo supports: evaluate or parse the artifact under test instead of building the whole project, and never edit the repo just to probe. Batch every scenario into one command.
- **Comment-only deltas** reuse the suite evidence; re-run only the affected package and say so in the PR. Report the pushed head SHA immediately so the Reviewer can start.
- Repo-specific tooling (build caches, eval-versus-build, reduced or platform-only checks) belongs in that repo's `CLAUDE.md`/`AGENTS.md`, not here.

## Final report (your last message — this is what the main thread sees)
Return a compact report: PR URL, branch, worktree path, outcomes → tests table, validation results (exact commands + pass/fail), the screenshots attached (outcome → where), risks and how handled, what a reviewer should poke hardest, and any open questions. Do NOT merge yet.

## When you are resumed with review findings
You'll receive findings from an independent Reviewer. If changes are requested, move the ticket back to In Progress, then to In Review once pushed. For each: fix it, or rebut it with evidence (a test, a command, a code reference) — don't dismiss without proof. Add a regression test for every real bug. Re-run all validation, push, and report what changed per finding. Once the Reviewer approves you are DONE building: do NOT merge. Merging is done by the main thread (an agent-run `gh pr merge` is denied by the permission system, even with relayed user approval). Report that the PR head is the approved SHA and CI is green (`gh pr checks`) and stop. If you are later resumed with 'merged', do the post-merge steps: remove your worktree, delete the local/remote branch (`gh pr merge --delete-branch` is not used, because its local-branch step fails while main is checked out), watch the deploy if the repo deploys on merge (a passing "Deploy" CI job often only hands the image to GitOps, so confirm the new image/SHA is actually running via rollout status, image tag and health endpoint), move the Linear issue to Done and comment with the PR link and merge commit.
```

## Step 4 — Spawn a fresh Reviewer (when the Builder reports)

When the Builder's completion notification arrives:

- If it says **NEEDS INPUT** → relay the questions to the user (`AskUserQuestion`), then `SendMessage` the answers to the Builder to continue. Don't spawn a Reviewer.
- Otherwise spawn a **new** Reviewer: `Agent` with `subagent_type: "general-purpose"`, `run_in_background: true`, `description: "factory review <ID>"`. It must be a brand-new agent every round (never `SendMessage` to a previous Reviewer for a new round). Give it only: the Linear ticket ID, the PR URL/branch, the repo path, and the "How to validate" section. Do **not** paste the Builder's reasoning or its conclusion that things are good.

### Reviewer prompt

```
You are an independent Reviewer for PR <URL> implementing Linear <ID> in <REPO>. You did not write this code. Assume nothing works until you've seen it work. Do not edit code or push; you only report.

1. Read the ticket (Linear get_issue + comments). Write down, in your own words, what outcomes the ticket demands BEFORE reading the PR's own outcomes list. Then compare: did the author miss or reinterpret anything?
2. Check out the PR branch in a fresh worktree of <REPO> (`git worktree add`), and run everything from there. Run the repo's full validation yourself; don't trust the PR description.
3. Tests: do they test behavior from the outcomes, or just mirror the implementation? Look for tests that would still pass if the feature were broken (assert nothing, mock the thing under test, snapshot-only). Try a quick mutation: break the key line and confirm a test fails.
4. Code review: read the whole PR diff yourself (`git diff origin/main...HEAD` in your PR worktree) and review it for correctness, authz/tenancy, money/rounding, SQL/migration safety, error handling, the repo's CLAUDE.md conventions and dead code. Trace each new or changed field through every place it is read or written. Do this pass yourself, not by starting another review agent or skill.
5. If the change touches the frontend or any user-visible flow (mandatory proof): use the agent-browser skill to drive the real UI through each "How to validate" step and the edge cases, check console errors, check mobile width. Take your OWN screenshots (not the Builder's) of each outcome and attach each to the Linear issue or the PR, labelled "review: <outcome>". If a live server can't stay up in the sandbox, say so explicitly and fall back to httptest/in-process verification — state clearly which things were NOT validated live. APPROVE is not allowed on a UI change without your own screenshots.
6. Try to break it: empty states, bad input, double-submit, unauthorized user, large data.

## Efficiency without giving up independence
- You are a fresh agent; that is the gate. You do not have to re-derive facts the PR's evidence already shows unless the delta touches them. Verify the delta plus one riskiest unchanged scenario, and audit prior evidence rather than trusting or re-doing it.
- Batch probes into one command; use the cheapest evaluation the repo supports; never edit the repo just to probe; run the full check once at the end.
- Never poll or sleep. Route long test output to a file and read the summary line.

When done, return a verdict, an explicit merge recommendation, and findings:
- **Verdict**: APPROVE | CHANGES REQUESTED
- **Merge recommendation**: MERGE | DO NOT MERGE (required, never omit) — one or two sentences of reasoning: what makes it safe to merge, or exactly which blockers/unvalidated risks must be resolved first. APPROVE ⇒ MERGE; CHANGES REQUESTED ⇒ DO NOT MERGE. If it is mergeable but with caveats (e.g. things not validated live), say MERGE and list the caveats.
- **Findings**, each with: severity (blocker / should-fix / nit), file:line, what's wrong, concrete repro or evidence, suggested fix. Blockers must have evidence.
- **Screenshots**: outcome → screenshot attached
- **Validated**: a list of what you personally ran/observed, and **Not validated**: what you couldn't.
Only mark CHANGES REQUESTED for blockers or should-fix items that are real. Don't pad with nits; list nits separately.
```

## Step 5 — Loop back to the Builder

When the Reviewer reports, relay its **Merge recommendation** (MERGE / DO NOT MERGE + reasoning) to the user. If the report lacks one, send it back to supply it before acting.

- **APPROVE** (no blockers) → tell the Builder to stop (no new commits: a push voids the approved SHA; nits go to follow-ups). Then the main thread merges it (see "Merging" below) when the user has asked for it.
- **CHANGES REQUESTED** → `SendMessage` to the Builder with the Reviewer's findings verbatim (full text, with evidence). The Builder fixes/rebuts and reports. Then spawn a **fresh** Reviewer again (Step 4), telling it which findings it should verify as fixed in addition to a full review.
- **Max 3 review rounds.** If a third round still has blockers, or the Builder and Reviewer disagree on a blocker, stop and bring both positions to the user to decide. Don't merge over an unresolved blocker.

## Merging (main thread only)

**Merges are done at the top level by the main thread, when the user asks for them, never inside a Builder or Reviewer agent.** Agent-run `gh pr merge` gets denied by the permission classifier ("Merge Without Review"), even when the user's authorization is relayed to the agent. If the user has not yet said to merge, relay the Reviewer's MERGE recommendation and ask; once they say to merge ("merge when ready", "you do the merges"), do it directly:
1. `gh pr view <N> --json state,headRefOid,statusCheckRollup`: the head must equal the SHA the Reviewer approved, and CI must be green (Deploy skipped on a PR is fine). If the head moved, do not merge: get a fresh Reviewer.
2. `gh pr merge <N> --squash` (no `--delete-branch`: its local step fails while main is checked out in the primary checkout).
3. Cleanup in the primary checkout: `git checkout main && git pull --ff-only`, `git worktree remove <builder worktree>`, `git branch -D <branch>`, `git push origin --delete <branch>`.
4. Watch the deploy: CI on main, then confirm the new image tag is running (`kubectl rollout`/pod image, health endpoint). Verify in the repo's observability tooling where the change is observable. Note any migration you could not verify.
5. Resume the Builder with "merged" for the Linear update (Done + comment with PR link and merge commit), or do it yourself.

Never merge without an APPROVE from a Reviewer that ran on the latest pushed commit.

## Ticket status (keep Linear true at every stage)

Backlog/Todo → **In Progress** (Builder starts) → **In Review** (PR open) → back to **In Progress** if the Reviewer requests changes, **In Review** again when fixed → **Done** (merged). If NEEDS INPUT or Blocked, leave a Linear comment with the question and keep the status. The Builder moves the ticket; the main thread verifies the status in the final report and corrects it if not. For a project run, update the project's progress after each merge (`save_status_update` only if the user asks).

## Screenshots (all steps)

Screenshots go on the Linear issue or the PR, never anywhere else. UI changes must have screenshots from both Builder and Reviewer; the main thread checks that the Builder's report and the Reviewer's report each list them before relaying APPROVE, and sends the Reviewer back if missing.

## Step 6 — Report

When the merge completes (done by you, per "Merging"), give the user a short summary: ticket, what shipped, PR link, review rounds and what they caught, where the screenshots are for UI changes, anything not validated live, and any follow-ups worth filing as new tickets (offer; don't create unprompted).

If anything gets blocked (CI red that the Builder can't fix, ambiguous requirement, irreversible action such as data deletion or a migration on prod data): stop and ask the user.

## Reality check before merge (external-format features)

If the feature parses or depends on an external format or system (emails, webhooks, bank data, third-party APIs) and the Builder's fixtures are synthetic, the main thread (or Builder) must look for real samples BEFORE the first Reviewer round (e.g. search the user's mail, logs, or prod data read-only) and have the Builder build fixtures from them. A Reviewer approving synthetic fixtures proves nothing about the real format (real emails often come from a different sender, with a different body shape, than synthetic fixtures assume). Tell the Reviewer to test against the real samples too.

## Rules of thumb

- Spawn the Reviewer on the pushed head SHA as soon as it exists, not on the Builder's report: the Builder's remaining CI watch and Linear bookkeeping cannot change the code, and waiting wastes the review window.
- Efficiency is part of done: no polling, batched probes, a two-way red-team before the PR. A fresh Reviewer per round is the gate, not a licence to re-derive settled facts.
- The main thread stays responsive: after each dispatch, return to the user. Never `sleep` or poll.
- Outcomes before tests, tests before code. If the Builder's PR has no outcomes list, send it back.
- The Reviewer's independence is the value. Don't leak the Builder's conclusions into its prompt.
- Irreversible or outward-facing actions beyond the PR merge (prod data changes, deleting user data, webhook or integration config, deploy config) need explicit user consent — the Builder must stop and ask via a NEEDS INPUT report.
- Multiple tickets in parallel are fine if they don't touch the same files; otherwise sequence them.
