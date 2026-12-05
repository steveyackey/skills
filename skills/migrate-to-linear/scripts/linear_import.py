#!/usr/bin/env python3
"""Import issues into a Linear team from a JSONL manifest, through Linear's GraphQL API.

Each manifest line is one issue:

    {"key": "docs/backlog/core/window-snap.md",
     "title": "Snap windows to screen edges",
     "description": "Markdown body",
     "source": "https://github.com/owner/repo/blob/<sha>/docs/backlog/core/window-snap.md",
     "state": "Done",
     "createdAt": "2026-09-20T15:04:00Z",
     "completedAt": "2026-10-02T18:30:00Z",
     "labels": ["App/scoot", "Bug"],
     "project": "scoot: Window switcher",
     "cycle": 3,
     "priority": 2}

Only "key" and "title" are required. "key" must be stable and unique: the issue's
Linear id is derived from it, so a re-run skips issues it already created.
Labels, projects, states and cycles must already exist; this script creates issues only.

It runs as a dry run unless --apply is given. The API key is read at run time from
--key-file when given, otherwise from the LINEAR_API_KEY environment variable, and is never printed.
"""

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

API_URL = "https://api.linear.app/graphql"
COMPLETED_TYPE = "completed"
MAX_RETRIES = 5
KEY_ENV = "LINEAR_API_KEY"


class LinearError(Exception):
    pass


class Linear:
    def __init__(self, api_key):
        self._api_key = api_key

    def query(self, document, variables=None):
        body = json.dumps({"query": document, "variables": variables or {}}).encode()
        for attempt in range(MAX_RETRIES):
            request = urllib.request.Request(
                API_URL,
                data=body,
                headers={"Content-Type": "application/json", "Authorization": self._api_key},
            )
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    payload = json.load(response)
            except urllib.error.HTTPError as error:
                if error.code == 429 and attempt < MAX_RETRIES - 1:
                    self._back_off(attempt)
                    continue
                try:
                    payload = json.load(error)
                except ValueError:
                    raise LinearError(f"HTTP {error.code} from Linear") from None
            errors = payload.get("errors")
            if errors:
                if _is_rate_limited(errors) and attempt < MAX_RETRIES - 1:
                    self._back_off(attempt)
                    continue
                raise LinearError("; ".join(e.get("message", str(e)) for e in errors))
            return payload["data"]
        raise LinearError("rate limited by Linear; try again later")

    def nodes(self, document, path, variables=None):
        """Collect every node of a paginated connection found at `path` in the response."""
        found, after = [], None
        while True:
            data = self.query(document, {**(variables or {}), "after": after})
            for step in path:
                data = data[step]
            found.extend(data["nodes"])
            if not data["pageInfo"]["hasNextPage"]:
                return found
            after = data["pageInfo"]["endCursor"]

    @staticmethod
    def _back_off(attempt):
        time.sleep(min(60, 5 * 2**attempt))


def _is_rate_limited(errors):
    return any((e.get("extensions") or {}).get("code") == "RATELIMITED" for e in errors)


PAGE = "pageInfo { hasNextPage endCursor }"

TEAM_QUERY = """
query($key: String!) {
  teams(filter: { key: { eq: $key } }) {
    nodes { id key name cyclesEnabled cycleIssueAutoAssignCompleted cycleLockToActive }
  }
}"""

STATES_QUERY = f"""
query($team: String!, $after: String) {{
  team(id: $team) {{ states(first: 100, after: $after) {{ nodes {{ id name type }} {PAGE} }} }}
}}"""

PROJECTS_QUERY = f"""
query($team: String!, $after: String) {{
  team(id: $team) {{ projects(first: 100, after: $after) {{ nodes {{ id name }} {PAGE} }} }}
}}"""

CYCLES_QUERY = f"""
query($team: String!, $after: String) {{
  team(id: $team) {{ cycles(first: 100, after: $after) {{ nodes {{ id number isPast isActive }} {PAGE} }} }}
}}"""

LABELS_QUERY = f"""
query($after: String) {{
  issueLabels(first: 250, after: $after) {{
    nodes {{ id name isGroup retiredBy {{ id }} team {{ id }} parent {{ id name groupType }} }}
    {PAGE}
  }}
}}"""

ISSUE_QUERY = """
query($id: String!) { issue(id: $id) { id identifier url archivedAt trashed } }"""

CREATE_MUTATION = """
mutation($input: IssueCreateInput!) {
  issueCreate(input: $input) { success issue { id identifier url } }
}"""


def read_api_key(args):
    if args.key_file:
        with open(os.path.expanduser(args.key_file), encoding="utf-8") as handle:
            key = handle.read().strip()
        if not key:
            sys.exit(f"{args.key_file} is empty.")
        return key
    key = os.environ.get(KEY_ENV, "").strip()
    if not key:
        sys.exit(f"No Linear API key: pass --key-file PATH, or set {KEY_ENV}.")
    return key


def issue_id(namespace, team_key, key):
    """A UUID v4-shaped id derived from the manifest key, so re-runs find the same issue."""
    digest = hashlib.sha256(f"{namespace}:{team_key}:{key}".encode()).digest()
    return str(uuid.UUID(bytes=digest[:16], version=4))


def parse_time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def load_manifest(path):
    items = []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if line.strip():
                try:
                    items.append(json.loads(line))
                except ValueError as error:
                    sys.exit(f"{path}:{number}: not valid JSON ({error})")
    return items


class Catalog:
    """The team's states, projects, cycles and labels, looked up by name."""

    def __init__(self, linear, team):
        self.team = team
        self.states = {s["name"].lower(): s for s in linear.nodes(STATES_QUERY, ["team", "states"], {"team": team["id"]})}
        self.projects = _by_name(linear.nodes(PROJECTS_QUERY, ["team", "projects"], {"team": team["id"]}))
        self.cycles = {int(c["number"]): c for c in linear.nodes(CYCLES_QUERY, ["team", "cycles"], {"team": team["id"]})}
        self.labels = {}
        for label in linear.nodes(LABELS_QUERY, ["issueLabels"]):
            usable = not label["isGroup"] and not label["retiredBy"]
            in_scope = label["team"] is None or label["team"]["id"] == team["id"]
            if usable and in_scope:
                self.labels.setdefault(label["name"].lower(), []).append(label)

    def label(self, reference):
        group, _, name = reference.rpartition("/")
        matches = [
            label for label in self.labels.get(name.strip().lower(), [])
            if not group or (label["parent"] and label["parent"]["name"].lower() == group.strip().lower())
        ]
        if len(matches) != 1:
            problem = "no label" if not matches else "more than one label"
            raise ValueError(f'{problem} matches "{reference}"; use "Group/Name" to pick one')
        return matches[0]


def _by_name(nodes):
    found = {}
    for node in nodes:
        found.setdefault(node["name"].lower(), []).append(node)
    return found


def build_input(item, catalog, namespace, now):
    """Turn one manifest item into IssueCreateInput, raising ValueError when it can't be imported."""
    for field in ("key", "title"):
        if not item.get(field):
            raise ValueError(f'missing "{field}"')

    team = catalog.team
    payload = {"id": issue_id(namespace, team["key"], item["key"]), "teamId": team["id"], "title": item["title"]}

    description = item.get("description") or ""
    if item.get("source"):
        description = f"{description}\n\nSource: {item['source']}".lstrip()
    if description:
        payload["description"] = description

    state = None
    if item.get("state"):
        state = catalog.states.get(item["state"].lower())
        if not state:
            raise ValueError(f'no status named "{item["state"]}"')
        payload["stateId"] = state["id"]

    created = parse_time(item["createdAt"]) if item.get("createdAt") else None
    completed = parse_time(item["completedAt"]) if item.get("completedAt") else None
    if created:
        if created >= now:
            raise ValueError("createdAt must be in the past")
        payload["createdAt"] = created.isoformat()
    if completed:
        if not created:
            raise ValueError("completedAt needs createdAt")
        if not state or state["type"] != COMPLETED_TYPE:
            raise ValueError("completedAt needs a completed status")
        if completed >= now or completed < created:
            raise ValueError("completedAt must be in the past and not before createdAt")
        payload["completedAt"] = completed.isoformat()

    labels = [catalog.label(reference) for reference in item.get("labels") or []]
    single_select_groups = [l["parent"]["id"] for l in labels if l["parent"] and l["parent"]["groupType"] == "singleSelect"]
    if len(single_select_groups) != len(set(single_select_groups)):
        raise ValueError("more than one label from a single-select group")
    if labels:
        payload["labelIds"] = [l["id"] for l in labels]

    if item.get("project"):
        projects = catalog.projects.get(item["project"].lower(), [])
        if len(projects) != 1:
            raise ValueError(f'{"no" if not projects else "more than one"} project named "{item["project"]}"')
        payload["projectId"] = projects[0]["id"]

    if item.get("cycle") is not None:
        cycle = catalog.cycles.get(int(item["cycle"]))
        if not cycle:
            raise ValueError(f"no cycle number {item['cycle']}")
        payload["cycleId"] = cycle["id"]

    if item.get("priority") is not None:
        payload["priority"] = int(item["priority"])

    return payload


def existing_issue(linear, identifier):
    try:
        return linear.query(ISSUE_QUERY, {"id": identifier})["issue"]
    except LinearError as error:
        if "not found" in str(error).lower():
            return None
        raise


def record(ledger, item, issue, outcome):
    if ledger:
        ledger.write(json.dumps({"key": item["key"], "outcome": outcome, "id": issue["id"],
                                 "identifier": issue["identifier"], "url": issue["url"]}) + "\n")
        ledger.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--team", required=True, help="Linear team key, such as ENG")
    parser.add_argument("--manifest", required=True, help="JSONL file, one issue per line")
    parser.add_argument("--key-file", help=f"file holding a Linear personal API key; defaults to ${KEY_ENV}")
    parser.add_argument("--apply", action="store_true", help="create issues; without it nothing is written")
    parser.add_argument("--only", action="append", default=[], metavar="KEY", help="import only this manifest key (repeatable)")
    parser.add_argument("--limit", type=int, help="import at most this many new issues")
    parser.add_argument("--ledger", help="append one JSON line per imported or existing issue: key, id, identifier, url")
    parser.add_argument("--id-namespace", default="migrate-to-linear",
                        help="change this to import the same keys again as new issues")
    args = parser.parse_args()

    items = load_manifest(args.manifest)
    keys = [item.get("key") for item in items]
    duplicates = sorted({k for k in keys if k and keys.count(k) > 1})
    if duplicates:
        sys.exit(f"Duplicate keys in manifest: {', '.join(duplicates)}")
    if args.only:
        missing = set(args.only) - set(keys)
        if missing:
            sys.exit(f"Not in manifest: {', '.join(sorted(missing))}")
        items = [item for item in items if item["key"] in args.only]

    linear = Linear(read_api_key(args))
    teams = linear.query(TEAM_QUERY, {"key": args.team})["teams"]["nodes"]
    if not teams:
        sys.exit(f"No Linear team with key {args.team}.")
    catalog = Catalog(linear, teams[0])
    now = datetime.now(timezone.utc)

    planned, problems = [], []
    for item in items:
        try:
            planned.append((item, build_input(item, catalog, args.id_namespace, now)))
        except ValueError as error:
            problems.append(f"{item.get('key') or '(no key)'}: {error}")

    team = catalog.team
    completed_without_cycle = sum(
        1 for _, payload in planned
        if "cycleId" not in payload and payload.get("stateId") in {s["id"] for s in catalog.states.values() if s["type"] == COMPLETED_TYPE}
    )
    print(f"Team {team['key']} ({team['name']}): {len(planned)} issues ready, {len(problems)} with problems.")
    if team["cyclesEnabled"] and team["cycleIssueAutoAssignCompleted"] and completed_without_cycle:
        print(f"Warning: {team['key']} adds completed issues to the active cycle. {completed_without_cycle} "
              "completed issues in this manifest have no cycle, so Linear may put them in the current one.")
    for problem in problems:
        print(f"  problem: {problem}")
    if problems:
        sys.exit("Fix the problems above before importing.")

    if not args.apply:
        print("Dry run: nothing was written. Add --apply to import.")
        return

    ledger = open(args.ledger, "a", encoding="utf-8") if args.ledger else None
    created = skipped = 0
    try:
        for item, payload in planned:
            if args.limit is not None and created >= args.limit:
                break
            found = existing_issue(linear, payload["id"])
            if found:
                state = " (archived or deleted)" if found["archivedAt"] or found["trashed"] else ""
                print(f"exists  {found['identifier']}{state}  {item['key']}")
                record(ledger, item, found, "exists")
                skipped += 1
                continue
            result = linear.query(CREATE_MUTATION, {"input": payload})["issueCreate"]
            if not result["success"] or not result["issue"]:
                sys.exit(f"Linear did not create {item['key']}.")
            issue = result["issue"]
            print(f"created {issue['identifier']}  {item['key']}  {issue['url']}")
            record(ledger, item, issue, "created")
            created += 1
    except LinearError as error:
        sys.exit(f"Stopped after {created} created, {skipped} already there: {error}")
    finally:
        if ledger:
            ledger.close()
    print(f"Done: {created} created, {skipped} already there.")


if __name__ == "__main__":
    main()
