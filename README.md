# skills

Claude Code plugins.

## Install

```bash
claude plugin marketplace add steveyackey/skills
claude plugin install yackey@steveyackey
```

## Skills

All skills live in the `yackey` plugin, so each runs as `/yackey:<skill>`.

### cut-the-noise

`/yackey:cut-the-noise [scope]` audits a repo's agent-facing text (CLAUDE.md, AGENTS.md, skills, rules, spec docs). It turns enforceable rules into lints, types and tests, deletes prose that restates code, then runs a pre-registered, blinded ablation eval and keeps only the text that measurably helps. It only runs when you invoke it.

Credit: adapted from [Lauren's (@poteto) prompt on X](https://x.com/poteto/status/2128595523787431957) and her [no-prose skill in pstack](https://github.com/cursor/plugins/tree/main/pstack/skills/no-prose), plus lessons from running it on a real repo: cut comments that aren't doc strings or truly needed (clarifying the code instead), rename anything named after an issue number, and keep commit gates to changed files only, with the full suite in CI.

### migrate-to-linear

`/yackey:migrate-to-linear [team or project]` moves a repo's planning text to Linear. Plans, specs and decision notes become Linear docs; GitHub issues, TODO files and backlog lists become Linear issues linked back to their source. Agent instructions and how-to-run steps stay in the repo. It reuses the workspace's labels and projects, finds tooling and links that depend on the moved files, and checks Linear for duplicates. It shows the full plan before it creates, closes or deletes anything. Large backlogs, done items included, go in through `scripts/linear_import.py`, which keeps their original created and completed dates; it reads a Linear API key from `--key-file` or `LINEAR_API_KEY` at run time. It needs the Linear MCP server and only runs when you invoke it.

### factory

`/yackey:factory <Linear ticket | project> [extra guidance]` takes a Linear ticket from spec to merged PR with background agents. A Builder agent works in its own worktree: it writes the desired outcomes, tests from those outcomes, then the code, and opens a PR. A fresh Reviewer agent each round runs code review, the repo's full validation and agent-browser checks, then returns a MERGE or DO NOT MERGE verdict with evidence. Findings go back to the Builder for up to three rounds, and the main thread merges only after an approval on the latest commit and only when you say to. It keeps the Linear status current. It needs the Linear MCP server. You can run it yourself, and agents can invoke it when asked to build, ship or burn down a Linear ticket or project; a subagent that can't start agents of its own does the Builder's part and hands the review and merge back to its caller. UI screenshots go on the Linear issue or the PR.
