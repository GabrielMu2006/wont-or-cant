"""Zero-dependency board checker for all teammates & AI agents (no gh CLI or login needed).

Usage:
    python scripts/check_board.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.error
import urllib.request

REPO = "tansir2024-coder/wont-or-cant"
API_BASE = f"https://api.github.com/repos/{REPO}"
HEADERS = {"User-Agent": "woc-check-board", "Accept": "application/vnd.github+json"}


def _get_json(url: str):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _git(*args: str) -> str:
    proc = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _latest_pr_feedback(pr_number: int) -> str:
    """Fetch the most recent review or issue comment summary on a PR."""
    latest_ts = ""
    latest_summary = "(暂无 Review 评论)"
    try:
        reviews = _get_json(f"{API_BASE}/pulls/{pr_number}/reviews?per_page=10")
        for r in reviews:
            ts = str(r.get("submitted_at", ""))
            state = str(r.get("state", ""))
            body = " ".join(str(r.get("body", "")).split())[:120]
            if ts >= latest_ts and (state or body):
                latest_ts = ts
                latest_summary = f"[{state}] {r['user']['login']}: {body or '(no body)'}"
    except Exception:
        pass
    try:
        comments = _get_json(f"{API_BASE}/issues/{pr_number}/comments?per_page=10")
        for c in comments:
            ts = str(c.get("created_at", ""))
            body = " ".join(str(c.get("body", "")).split())[:120]
            if ts >= latest_ts and body:
                latest_ts = ts
                latest_summary = f"[COMMENT] {c['user']['login']}: {body}"
    except Exception:
        pass
    return latest_summary


def main() -> int:
    try:
        issues = _get_json(f"{API_BASE}/issues?state=open&per_page=50")
        main_ref = _get_json(f"{API_BASE}/commits/main")
    except urllib.error.URLError as exc:
        print(f"[warn] Could not reach GitHub API: {exc}", file=sys.stderr)
        return 1

    remote_sha = str(main_ref.get("sha", ""))[:7]
    remote_msg = str(main_ref.get("commit", {}).get("message", "")).splitlines()[0]
    local_head = _git("rev-parse", "--short=7", "HEAD")
    is_ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", main_ref.get("sha", ""), "HEAD"],
        capture_output=True,
        check=False,
    ).returncode == 0

    print("=" * 78)
    print(f"REPO: https://github.com/{REPO}")
    print(f"REMOTE main: {remote_sha} | {remote_msg}")
    print(f"LOCAL  HEAD: {local_head or 'unknown'}")
    if not is_ancestor:
        print("!!! OUTDATED: 你的分支尚未包含最新 origin/main，请先运行:")
        print("    git fetch origin && git merge origin/main")
    else:
        print("OK: 当前分支已包含最新 origin/main。")
    print("=" * 78)

    announcements = []
    claims = []
    prs = []
    for item in issues:
        if "pull_request" in item:
            prs.append(item)
            continue
        title = str(item.get("title", ""))
        labels = {str(lbl.get("name", "")).lower() for lbl in item.get("labels", [])}
        if "announcement" in labels or "READ FIRST" in title.upper():
            announcements.append(item)
        else:
            claims.append(item)

    if announcements:
        print("\n[PINNED ANNOUNCEMENT / LIVE HOT UPDATES]")
        for ann in announcements:
            print(f"\n--- Issue #{ann['number']}: {ann['title']} ---")
            print(ann.get("body", "").strip())
            print("--- END ANNOUNCEMENT ---")

    print(f"\n[OPEN CLAIM ISSUES ({len(claims)})]")
    if not claims:
        print("  (none)")
    for c in claims:
        print(f"  #{c['number']} ({c['user']['login']}): {c['title']}")

    print(f"\n[OPEN PULL REQUESTS ({len(prs)})]")
    if not prs:
        print("  (none)")
    for p in prs:
        print(f"  PR #{p['number']} ({p['user']['login']}): {p['title']}")
        print(f"     Latest feedback: {_latest_pr_feedback(int(p['number']))}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
