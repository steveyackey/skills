---
name: careful-cluster-updates
description: Work through dependency-update PRs (Renovate, Dependabot) on a Flux-managed Kubernetes cluster one at a time, lowest risk first. Reads every release note in range, renders chart diffs with the live values, checks CRDs against the cluster, takes and verifies off-cluster backups before anything a database or its object store depends on, merges, reconciles, and checks health and telemetry before moving on. Stops and asks on irreversible or unclear steps.
disable-model-invocation: true
argument-hint: "[repo] [PR numbers or 'all'] [extra rules, e.g. which data must never be lost]"
---

# Careful cluster updates

Target: $ARGUMENTS. If no repo is given, use the GitOps repo in the working directory. The user's own rules (data that must not be lost, things not to touch, who merges what) override everything here; restate them back before starting.

The scripts in `scripts/` in this skill's folder do every check that has a right answer. Run them instead of eyeballing. This file only covers decisions they can't make.

| Script | Use |
|---|---|
| `release-notes <owner/repo> <from> <to>` | Every GitHub release in range, saved to disk, with risk lines flagged |
| `chart-diff <release> <ns> <chart> <old> <new> [--repo URL] [--values F] [--old-values F]` | Renders both chart versions with the live values: schema errors, added/removed objects, images, per-object diff, then `crd-check` |
| `crd-check <manifest.yaml>...` | CRDs vs the live cluster: lost storedVersions (blocker), storage-version changes, unserved versions, CRDs a chart stops shipping |
| `args-check <manifest.yaml> [container] [--image IMG]` | Runs the image with the manifest's exact command and args, offline; fails on flag-parsing or config-validation errors |
| `stale-managed-fields <api-group> [--fix]` | Objects with managedFields under a non-storage apiVersion; these break server-side apply once a controller writes a field only the new schema has |
| `flux-health` | Every Kustomization and HelmRelease not Ready; exit 1 if any |
| `http-baseline capture\|compare <file> [--resolve-ip IP] [--hosts F]` | Status code per ingress host, before vs after |
| `cnpg-backup-verify <cluster> <ns> [--plugin NAME\|--barman]` | On-demand Backup, then a WAL switch, then proof that WAL is archived past the backup's end |
| `pg-dump-offcluster <cluster> <ns> <dir> <age-recipient> --require db,... --identity F` | Encrypted `pg_dumpall` to this machine, decrypt-verified, required DBs present |
| `s3-mirror <endpoint\|port-forward:ns/svc:port> <dir> <ns/secret:bucket>...` | Read-only bucket copy to this machine, count and bytes verified |
| `ship <pr> <kustomization> [dependents...]` | Merge if checks pass, then reconcile the source, the owner and dependents, then run `flux-health` |

## 1. Baseline before touching anything

- Run `flux-health` and `http-baseline capture`. Note anything already broken, so you don't blame an update for it later.
- Query the telemetry backend (for example the Honeycomb MCP connector) for the last hour: error and connection-error log lines per namespace, 5xx counts at the ingress, and ingest volume per collector or node. Keep the query links. "After" checks compare against these.
- List the open update PRs. For each, record the current and target versions, the files touched, and whether CI actually validates what changed. CI that runs kubeconform usually doesn't check a chart's values schema.

## 2. Order the work

Lowest risk first: patch releases of leaf apps, then minors, then majors, then core pieces (ingress, CNI, cert-manager, the GitOps controller itself, tunnels). Anything that holds data (database operators, their backup plugins, object storage, CSI) goes last, one at a time.

Split a PR when it changes several things that should roll separately, such as a canary instance and the main one, or a CRD bundle and the controller that needs it. Don't merge a bot PR as-is just because CI is green. Make the needed value changes on its branch.

## 3. Per update: read, then prove

1. `release-notes` across the whole range. Read every flagged line, and read the full notes of every major. When the notes point at an upgrade guide or migration doc, read that too. Check the app's own release notes as well as the chart's: a chart major can hide an app minor, and the reverse.
2. `chart-diff` with the live values. A render or schema failure means the values need migrating first. Make the change on the PR branch and render again. Any `image +` line means reading that image's notes too.
3. `crd-check` result:
   - **BLOCKER**: stop.
   - **Storage version change**: a revert needs storedVersions cleanup; plan it before merging.
   - **Operator upgrades**: run `stale-managed-fields <group>`; fix any hits (`--fix`, metadata only) before merging.
   - **A chart stops shipping CRDs**: Flux leaves them in place without an owner. Give them one in git (vendored, pinned) before anything needs a newer version.
4. **Generated config:** when the change alters a config file the chart generates (collectors, proxies), extract it from the render and validate it with the target binary (`<binary> validate --config ...`). Also run the old values through it as a negative control. A chart merging its defaults with your values is a classic source of crashes that no diff will show.
5. **Container args:** when the image changes on a workload whose manifest passes flags, or when you change the flags, run `args-check` on the manifest (use `--image` for the new tag when the manifest still holds the old one). `--help` shows which flags exist, not the syntax they accept: some parsers reject `--flag=true` for a bool.
6. **Server-side dry run** of new or changed manifests, as the GitOps field manager. Client-side dry runs give false errors on CRDs with admission rules.
   `kubectl apply --server-side --dry-run=server --field-manager=kustomize-controller --force-conflicts -f <file>`
7. **Write the rollback before merging:**
   - Is the change reversible? Watch for one-way steps: data-format upgrades, "cannot be downgraded" notes, immutable fields, admission policies that block older CRD bundles.
   - If it isn't reversible, or the notes describe a manual migration you aren't sure of, **stop and ask**.

## 4. Data-safety gate (anything a database depends on)

Use this for database operators, their CRDs and images, backup plugins, the object store under the backups, and the storage under any of those. Before merging:

1. `cnpg-backup-verify` (or the equivalent for your engine) must print OK.
2. `pg-dump-offcluster` must print OK, written somewhere **off the cluster** with `--require` naming the databases that must survive. An object-store backup doesn't count: it is one of the things being changed.
3. For object-store upgrades: `s3-mirror` every bucket you can't lose first, and check the size is what you expect.
4. For operator minor or major bumps: restore the newest backup into a throwaway cluster, compare row counts of the critical databases with production, then tear it down.
5. Check the database's own nightly jobs, and any off-site copy, are still on schedule afterwards.

If any step is unclear (where the data lives, whether the backup covers it, how to roll back), stop and leave it for the owner.

## 5. Merge, watch, confirm

- `ship <pr> <owner-kustomization> <dependents...>`. A HelmRelease whose values come from an unwatched ConfigMap needs `flux reconcile hr <name> -n <ns>` as well.
- Watch the rollout itself (`kubectl rollout status`), not only Flux's Ready condition. For single-replica Deployments `rollout status` can say "successfully rolled out" while the new pod crash-loops: check the pod and its first log lines too.
- Then compare against the baseline:
  - `flux-health`
  - `http-baseline compare`
  - the service's own smoke test (the API it serves, a real request through it)
  - the same telemetry queries over the change window
- After an operator upgrade, run `flux-health` again one reconcile interval later (10 min or more). Some breakage only shows once the new controller writes status.
- Read the new pods' warnings. Pre-existing problems turn up here, like a scrape target that has been failing for weeks; fix those separately and say so.
- **If it breaks:** `git revert` the merge and reconcile. If the release hangs and blocks its Kustomization, patch the HelmRelease back to the reverted values (identical to git, so no drift), force-reconcile it, then reconcile the Kustomization and its dependents. Write an RCA covering what the pre-merge checks missed, and add that check to this skill.

## 6. Record

Keep a sources table in the repo: every fact that drove a merge, skip or config change, the URL it came from, and how it was verified live. At the end, report three lists: what was updated, what was skipped and why, and what needs a human (permissions, irreversible upgrades, one-way migrations, anything you stopped on).
