# skills

Claude Code plugins.

## Install

```bash
claude plugin marketplace add steveyackey/skills
claude plugin install agent-text@steveyackey
```

## Plugins

### agent-text

`/agent-text:audit [scope]` audits a repo's agent-facing text (CLAUDE.md, AGENTS.md, skills, rules, spec docs). It turns enforceable rules into lints, types and tests, deletes prose that restates code, then runs a pre-registered, blinded ablation eval and keeps only the text that measurably helps. It only runs when you invoke it.

Credit: adapted from [Lauren's (@poteto) prompt on X](https://x.com/poteto/status/2128595523787431957), plus lessons from running it on a real repo: don't let instruction files force workflow choices, and keep commit gates to changed files only, with the full suite in CI.
