#!/usr/bin/env python3
"""Build the delivery summary pages under docs/.

Usage:
  python scripts/make_summary.py <issue#>

Writes docs/summary/<n>.html and docs/summary/<n>.json for the change that
closes the issue, then rebuilds docs/framework.html from every summary JSON.

Only collect() calls gh or git. The rendering functions take plain data, so
the unit tests need no network.
"""
import argparse
import html
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

AGENTS = {"engineering-manager", "qa", "engineer", "release-engineer"}
TAG_RE = re.compile(r"\[agent:\s*([a-z-]+)\]")

ROLE_CLASS = {
    "human": "h",
    "engineering-manager": "m",
    "qa": "q",
    "engineer": "e",
    "release-engineer": "r",
    "ci": "c",
}

CSS = """
:root{--bg:#f7f7f5;--card:#fff;--ink:#1d1d1b;--mute:#6b6b66;--line:#dcdcd6;--ok:#0b6b4b}
*{box-sizing:border-box}
body{margin:0;font:15px/1.55 system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}
main{max-width:1000px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:24px;margin:0 0 4px} h2{font-size:16px;margin:28px 0 10px}
.sub{color:var(--mute);margin:0 0 16px}
.desc{background:var(--card);border:1px solid var(--line);border-left:4px solid #2b4c9b;border-radius:10px;padding:12px 16px;margin:0 0 18px;font-size:14px}
.legend{font-size:13px;color:var(--mute);margin-bottom:8px}
.flow{display:flex;flex-wrap:wrap;gap:8px}
.node{flex:1 1 130px;min-width:130px;border-radius:10px;padding:10px 12px;border:1px solid var(--line)}
.node small{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.04em;opacity:.8}
.node strong{display:block;font-size:14px}
.h{background:#fdf0d5;color:#8a5a00}.m{background:#e3eafa;color:#2b4c9b}.q{background:#f1e3f6;color:#7a2f8f}
.e{background:#dff3ea;color:#0b6b4b}.r{background:#fbe6da;color:#8a3b12}.c{background:#e4e9ee;color:#33424f}
.end{background:#d6f0e0;color:var(--ok)}
.tally{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px}
.tl{border-radius:10px;padding:8px 12px;border:1px solid var(--line);font-size:13px}
.tl b{display:block}.tl span{font-weight:700}
.timeline{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:6px 16px}
.row{display:grid;grid-template-columns:150px 180px 1fr;gap:12px;padding:10px 0;border-bottom:1px solid var(--line);font-size:14px}
.row:last-child{border-bottom:0}
.t{color:var(--mute);font-size:13px}
.who{font-weight:600;font-size:13px;padding:2px 8px;border-radius:999px;width:fit-content;white-space:nowrap}
.inf{font-size:12px;color:var(--mute);font-style:italic}
.note{font-size:12.5px;color:var(--mute);background:var(--card);border:1px dashed var(--line);border-radius:10px;padding:10px 14px;margin-top:14px}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);font-size:14px}
th,td{text-align:left;padding:8px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{background:#efefea;font-size:12px;text-transform:uppercase;color:var(--mute)}
code{background:#ececE6;padding:1px 5px;border-radius:4px;font-size:13px}
footer{margin-top:28px;font-size:12px;color:var(--mute)}
"""


def esc(value):
    """HTML-escape any text that came from GitHub or git."""
    return html.escape(str(value or ""), quote=True)


def parse_agent_tag(text):
    """Return the agent named in an [agent: <name>] tag, or None if absent or unknown."""
    match = TAG_RE.search(text or "")
    if match and match.group(1) in AGENTS:
        return match.group(1)
    return None


def infer_commit_actor(headline):
    """Best guess for a commit with no agent tag: test commits are QA's, the rest the engineer's."""
    return "qa" if headline.startswith("test:") else "engineer"


def extract_goal(body):
    """Return the text under the Goal heading of an issue body (form or hand-written), capped at 400 chars."""
    match = re.search(r"^#{2,3} Goal\s*\n(.*?)(?=^#{2,3} |\Z)", body or "", re.M | re.S)
    text = match.group(1).strip() if match else ""
    return text[:400]


def _parse_time(value):
    return datetime.fromisoformat((value or "1970-01-01T00:00:00").replace("Z", "+00:00"))


def build_events(issue, comments, commits, pr):
    """Turn raw GitHub data into one time-ordered list of events.

    Each event: {"time", "actor", "text", "inferred"}. actor is "human", "ci" or an agent name.
    """
    events = [{
        "time": issue["createdAt"],
        "actor": "human",
        "text": "Submitted the ticket: " + issue["title"],
        "inferred": False,
    }]

    for comment in comments:
        agent = parse_agent_tag(comment.get("body", ""))
        if agent is None:
            continue  # untagged comments are not attributed to any agent
        first_line = (comment["body"].splitlines() or [""])[0]
        events.append({
            "time": comment["createdAt"],
            "actor": agent,
            "text": TAG_RE.sub("", first_line).strip()[:160],
            "inferred": False,
        })

    for commit in commits:
        headline = commit.get("messageHeadline", "")
        agent = parse_agent_tag(headline + "\n" + commit.get("messageBody", ""))
        events.append({
            "time": commit["authoredDate"],
            "actor": agent or infer_commit_actor(headline),
            "text": "Commit: " + headline,
            "inferred": agent is None,
        })

    if pr and pr.get("mergedAt"):
        events.append({
            "time": pr["mergedAt"],
            "actor": "ci",
            "text": "Required checks green. PR squash-merged by auto-merge.",
            "inferred": False,
        })

    return sorted(events, key=lambda e: _parse_time(e["time"]))


def tally_events(events):
    """Count steps per actor, in order of first appearance: [(actor, count), ...]."""
    counts = {}
    for event in events:
        counts[event["actor"]] = counts.get(event["actor"], 0) + 1
    return list(counts.items())


def actor_label(actor):
    if actor == "human":
        return "\U0001F464 Human"
    if actor == "ci":
        return "⚙ GitHub CI"
    return "\U0001F916 " + actor


def render_change_page(meta, events, checks):
    """Return the HTML for one change. meta: number, title, description, pr_number, merged."""
    tally = tally_events(events)
    inferred = any(e["inferred"] for e in events)

    flow = "".join(
        '<div class="node {cls}"><small>{label}</small><strong>{count} step{s}</strong></div>'.format(
            cls=ROLE_CLASS.get(actor, "c"),
            label=esc(actor_label(actor)),
            count=count,
            s="" if count == 1 else "s",
        )
        for actor, count in tally
    )
    flow += '<div class="node end"><small>End state</small><strong>{}</strong></div>'.format(
        "Merged" if meta.get("merged") else "Not merged"
    )

    tally_html = "".join(
        '<div class="tl {cls}"><b>{label}</b><span>{count}</span> step{s}</div>'.format(
            cls=ROLE_CLASS.get(actor, "c"),
            label=esc(actor_label(actor)),
            count=count,
            s="" if count == 1 else "s",
        )
        for actor, count in tally
    )

    rows = "".join(
        '<div class="row"><div class="t">{time}</div>'
        '<div><span class="who {cls}">{label}</span>{inf}</div>'
        '<div>{text}</div></div>'.format(
            time=esc(e["time"].replace("T", " ").replace("Z", " UTC")[:20]),
            cls=ROLE_CLASS.get(e["actor"], "c"),
            label=esc(actor_label(e["actor"])),
            inf=' <span class="inf">(inferred)</span>' if e["inferred"] else "",
            text=esc(e["text"]),
        )
        for e in events
    )

    check_rows = "".join(
        "<tr><td>{}</td><td>{}</td></tr>".format(esc(c.get("name")), esc(c.get("state")))
        for c in checks
    ) or '<tr><td colspan="2">No checks reported.</td></tr>'

    pr_text = "PR #{}".format(meta["pr_number"]) if meta.get("pr_number") else "No PR found"
    inferred_note = (
        "<p>Some steps are marked (inferred): the agent tag was missing, so the actor was guessed "
        "from the commit message.</p>"
        if inferred else ""
    )

    return """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Delivery summary: issue #{number}</title>
<style>{css}</style></head>
<body><main>
<p><a href="../framework.html">How the framework works</a></p>
<h1>{title}</h1>
<p class="sub">Issue #{number} &middot; {pr_text} &middot; {status}</p>
<div class="desc"><strong>About the change:</strong> {description}</div>
<h2>How the change moved</h2>
<div class="legend">Human = person. Agent = Claude Code subagent from <code>.claude/agents/</code>. GitHub CI = automation, no AI.</div>
<div class="flow">{flow}</div>
<h2>Who did what</h2>
<div class="tally">{tally_html}</div>
<h2>Timeline</h2>
<div class="timeline">{rows}</div>
<h2>CI checks</h2>
<table><tr><th>Check</th><th>State</th></tr>{check_rows}</table>
<div class="note"><strong>Attribution:</strong> every agent pushes as the repo owner, so git authors cannot show which agent acted. Actors come from the <code>[agent: &lt;name&gt;]</code> tags. {inferred_note}</div>
<footer>Generated by scripts/make_summary.py from GitHub issue, PR, checks and commit data. All values are HTML-escaped.</footer>
</main></body></html>
""".format(
        css=CSS,
        number=meta["number"],
        title=esc(meta["title"]),
        pr_text=esc(pr_text),
        status="Merged" if meta.get("merged") else "Not merged",
        description=esc(meta.get("description") or "No description in the issue Goal."),
        flow=flow,
        tally_html=tally_html,
        rows=rows,
        check_rows=check_rows,
        inferred_note=inferred_note,
    )


def render_framework_page(changes):
    """Return the HTML for the generic framework page. changes: list of meta dicts from summary JSON files."""
    if changes:
        index_rows = "".join(
            '<tr><td>#{number}</td><td>{title}</td><td>{pr}</td>'
            '<td><a href="summary/{number}.html">View timeline</a></td></tr>'.format(
                number=int(c["number"]),
                title=esc(c["title"]),
                pr="#{}".format(int(c["pr_number"])) if c.get("pr_number") else "-",
            )
            for c in sorted(changes, key=lambda c: int(c["number"]))
        )
    else:
        index_rows = '<tr><td colspan="4">No changes delivered yet.</td></tr>'

    return """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>How the agentic delivery framework works</title>
<style>{css}</style></head>
<body><main>
<h1>An agentic delivery framework</h1>
<p class="sub">A human writes a GitHub issue. Agents turn it into a pull request. Automated checks decide whether it merges.</p>
<h2>The pipeline</h2>
<div class="flow">
<div class="node h"><small>Human</small><strong>Opens a ticket</strong></div>
<div class="node m"><small>Agent: engineering-manager</small><strong>Intake and requirements.md</strong></div>
<div class="node r"><small>Agent: release-engineer</small><strong>Branch from main</strong></div>
<div class="node q"><small>Agent: qa</small><strong>Tests from requirements only</strong></div>
<div class="node e"><small>Agent: engineer</small><strong>Plan, build, unit tests, push</strong></div>
<div class="node r"><small>Agent: release-engineer</small><strong>Open PR, enable auto-merge</strong></div>
<div class="node c"><small>GitHub CI</small><strong>gitleaks and verify</strong></div>
<div class="node end"><small>Result</small><strong>Squash-merge</strong></div>
</div>
<p>If CI is red, only the failing check and at most 40 lines of output go back to the engineer. After 3 cycles, or on a secret finding, the manager stops and escalates on the issue.</p>
<h2>Who does what</h2>
<table>
<tr><th>Role</th><th>Type</th><th>Model</th><th>Owns</th><th>Must not</th></tr>
<tr><td>engineering-manager</td><td>Agent</td><td>sonnet</td><td>Intake, requirements, dispatch, progress comments</td><td>Write code, merge</td></tr>
<tr><td>qa</td><td>Agent</td><td>opus</td><td>Acceptance tests from requirements, advisory report</td><td>Read the plan, decide merges</td></tr>
<tr><td>engineer</td><td>Agent</td><td>opus</td><td>Plan, implementation, unit tests, CI fixes</td><td>Touch protected paths, merge</td></tr>
<tr><td>release-engineer</td><td>Agent</td><td>haiku</td><td>Branches, PRs, auto-merge, CI maintenance</td><td>Change app code or tests</td></tr>
<tr><td>GitHub CI</td><td>Automation</td><td>none</td><td>gitleaks and verify (unit and qa suites)</td><td>n/a</td></tr>
</table>
<h2>Why a merge can be trusted without a human reviewer</h2>
<p><strong>Hard controls (GitHub):</strong> required CI checks, branch protection so main changes only by PR, CODEOWNERS for <code>.github/</code>, <code>.claude/</code>, <code>scripts/</code> and <code>CLAUDE.md</code>, auto-merge only when checks are green.</p>
<p><strong>Soft controls (agent prompts):</strong> QA does not see the plan, one ticket per PR, tests for every behaviour change, no agent merges.</p>
<p>Known limits are listed in the repo README.</p>
<h2>Try it</h2>
<ol>
<li>Open an issue with the Ticket form.</li>
<li>In a terminal at the repo root: <code>claude --agent engineering-manager</code>, then <code>/deliver &lt;issue#&gt;</code>.</li>
<li>Each agent comment and commit ends with an <code>[agent: &lt;name&gt;]</code> tag. A timeline page is added under <code>docs/summary/</code>.</li>
</ol>
<h2>Delivered changes</h2>
<table><tr><th>Issue</th><th>Change</th><th>PR</th><th>Timeline</th></tr>{index_rows}</table>
<footer>Generated by scripts/make_summary.py.</footer>
</main></body></html>
""".format(css=CSS, index_rows=index_rows)


def run(cmd):
    """Run a command and return stdout as text. Failures give empty output, handled by callers."""
    result = subprocess.run(cmd, capture_output=True, check=False)
    return result.stdout.decode("utf-8", errors="replace")


def gh_json(args, default):
    try:
        return json.loads(run(["gh", *args]))
    except ValueError:
        return default


def collect(number):
    """Gather issue, PR, commits and checks for one issue number from gh."""
    issue = gh_json(
        ["issue", "view", str(number), "--json", "title,body,author,createdAt,comments"], None
    )
    if issue is None:
        raise SystemExit("make_summary: could not read issue #{}; is gh logged in?".format(number))

    pr_list = gh_json(["pr", "list", "--state", "all", "--limit", "200",
                       "--json", "number,mergedAt,body"], [])
    pr = next(
        (p for p in pr_list
         if re.search(r"closes\s+#{}\b".format(number), p.get("body") or "", re.I)),
        None,
    )

    commits, checks = [], []
    if pr:
        details = gh_json(["pr", "view", str(pr["number"]), "--json", "commits"], {})
        commits = details.get("commits", [])
        checks = gh_json(["pr", "checks", str(pr["number"]), "--json", "name,state"], [])

    return issue, pr, commits, checks


def write_change(number, issue, pr, commits, checks):
    events = build_events(issue, issue.get("comments", []), commits, pr)
    meta = {
        "number": number,
        "title": issue["title"],
        "description": extract_goal(issue.get("body", "")),
        "pr_number": pr["number"] if pr else None,
        "merged": bool(pr and pr.get("mergedAt")),
    }
    summary_dir = DOCS / "summary"
    summary_dir.mkdir(parents=True, exist_ok=True)
    (summary_dir / "{}.html".format(number)).write_text(
        render_change_page(meta, events, checks), encoding="utf-8")
    (summary_dir / "{}.json".format(number)).write_text(
        json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def rebuild_framework():
    changes = []
    for path in sorted((DOCS / "summary").glob("*.json")):
        changes.append(json.loads(path.read_text(encoding="utf-8")))
    (DOCS / "framework.html").write_text(render_framework_page(changes), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Build delivery summary pages under docs/.")
    parser.add_argument("issue", type=int, help="issue number the change closes")
    args = parser.parse_args()

    issue, pr, commits, checks = collect(args.issue)
    meta = write_change(args.issue, issue, pr, commits, checks)
    rebuild_framework()
    # ASCII only: the Windows console may not print emoji or non-Latin titles.
    print("Wrote docs/summary/{0}.html and docs/framework.html".format(args.issue))


if __name__ == "__main__":
    main()
