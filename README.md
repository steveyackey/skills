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

### careful-cluster-updates

`/yackey:careful-cluster-updates [repo] [PRs] [rules]` works through dependency-update PRs on a Flux-managed Kubernetes cluster one at a time, lowest risk first. Scripts do every check that has a right answer:
- fetch all release notes in range
- render the chart diff with the live values, including values-schema errors
- check CRDs against the cluster, including storedVersions and CRDs a chart stops shipping
- Flux health and per-host HTTP baselines
- a CloudNativePG backup with proof the WAL was archived
- a verified, encrypted off-cluster `pg_dumpall`
- a verified S3 bucket mirror
- run a workload's image with its exact args, offline
- find objects with managedFields under an old apiVersion
- merge and reconcile

The skill text keeps only the judgment calls: ordering, when a bot PR needs value changes, when a step is one-way, the data-safety gate before anything a database depends on, and when to stop and ask. It only runs when you invoke it.

### formal-verification

`/yackey:formal-verification [property | code | protocol]` chooses and runs the right verification method for a property that must hold for every input, not just the ones a test tried. It picks by property and language: proof assistants (Lean, Coq/Rocq, Isabelle, Agda, Dafny, F*, Why3) for unbounded algorithms, data structures and refinement; bounded implementation checkers (Kani, Prusti, Creusot, CBMC, JBMC, ESBMC, Frama-C, SPARK, Gobra, Miri) for panics, overflow, out-of-bounds and contracts in the real code; and protocol tools (TLA+/PlusCal, TLC, Apalache, Alloy, P, SPIN, Ivy) for concurrency, crashes and interleavings. It has language rows for C#/.NET (Coyote, P, FsCheck, a Dafny core) and TypeScript/JavaScript (fast-check, Jazzer.js, Stryker, coq-of-ts), and a dedicated "when Lean is the right proof assistant" section against Isabelle, Coq, Agda, Dafny and F*. It keeps the evidence honest: bounded versus unbounded, machine integers versus mathematics, model drift, trusted base, and what the model abstracts. It works language-agnostically and points at the weakest tool that answers the question.
