"""Promote guard: refuse unless the CEO bus holds a Chief Executive gate PASS for this exact Worker version.

usage: py -3.14 scripts/gate_check.py <worker-version-id>

Passes only when a comment on getlumic/ceo-claude-bus PR #1 starts with "[FROM: Chief Executive]"
and names the version (its first 8 characters are enough) with "PASS" in the same clause, where that
clause has no FAIL, "dead" or "never". A gate sent only by doorbell does not count: ask the Chief
Executive to post it on the bus first. Exit 0 = go, 1 = stop.
Needs `gh` signed in with read access to the bus repo.
"""
import json, re, subprocess, sys

sys.stdout.reconfigure(encoding="utf-8")
if len(sys.argv) != 2 or not re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f-]{27})?", sys.argv[1]):
    sys.exit("usage: gate_check.py <worker-version-id>")
short = sys.argv[1][:8]
out = subprocess.run(["gh", "api", "--paginate", "repos/getlumic/ceo-claude-bus/issues/1/comments?per_page=100"],
                     capture_output=True, text=True, encoding="utf-8")
if out.returncode:
    sys.exit("STOP: could not read the CEO bus: " + (out.stderr or out.stdout).strip()[:300])
pages = json.loads("[" + out.stdout.replace("][", "],[") + "]")
comments = [c for page in pages for c in (page if isinstance(page, list) else [page])]
CLAUSE = re.compile(r"(?<!\d)\.(?=\s)|;|\n")
OK = re.compile(r"\bPASS\b")
NO = re.compile(r"\bFAIL\b|\bdead\b|\bnever\b", re.I)


def passes(body):
    # PASS and the version must sit in the same clause, so "25e2cdeb is dead; X PASS" does not count
    return any(short in cl and OK.search(cl) and not NO.search(cl) for cl in CLAUSE.split(body))


hits = [c for c in comments if c["body"].lstrip().startswith("[FROM: Chief Executive]") and passes(c["body"])]
if not hits:
    print(f"STOP: no Chief Executive gate PASS for {short} on the CEO bus. Do not promote.")
    sys.exit(1)
c = hits[-1]
print(f"GO: Chief Executive gate PASS for {short}: {c['html_url']} ({c['created_at']})")
