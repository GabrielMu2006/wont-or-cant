"""GitHub-native multi-agent coordination CLI (for both Worker and Integrator agents).

Commands:
    python scripts/agent_ops.py status
    python scripts/agent_ops.py next
    python scripts/agent_ops.py verify-pr --task T01 [--base main]
    python scripts/agent_ops.py complete T01 --pr 12
    python scripts/agent_ops.py sync-board
    python scripts/agent_ops.py validate-repo
    python scripts/agent_ops.py bootstrap-issues [--dry-run]
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TASKS_FILE = ROOT / "tasks" / "tasks.json"
BOARD_FILE = ROOT / "tasks" / "BOARD.md"
HANDOFFS_DIR = ROOT / "handoffs"

REQUIRED_HANDOFF_SECTIONS = (
    "## 1. Summary of Changes",
    "## 2. Interface & Contract for Downstream Agents",
    "## 3. Verification Evidence",
    "## 4. Known Limitations / Risks / Next Steps",
)

INTEGRATOR_ONLY_FILES = {
    "SPEC.md",
    "AGENTS.md",
    "INTEGRATOR.md",
    "tasks/tasks.json",
    "tasks/BOARD.md",
}

FORBIDDEN_PATTERNS = (
    "*.safetensors",
    "*.bin",
    "*.pt",
    "*.pth",
    "*.ckpt",
    ".env",
    ".env.*",
    "data/*.jsonl",
    "data/*/*.jsonl",
    "checkpoints/*",
    "models/*",
)

MAX_TRACKED_FILE_BYTES = 5 * 1024 * 1024  # 5 MB


def load_tasks_doc(tasks_path: Path = TASKS_FILE) -> dict[str, Any]:
    return json.loads(tasks_path.read_text(encoding="utf-8"))


def save_tasks_doc(doc: dict[str, Any], tasks_path: Path = TASKS_FILE) -> None:
    tasks_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def compute_effective_status(task: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> str:
    raw = task["status"]
    if raw == "done":
        return "DONE"
    deps = task.get("depends_on", [])
    if all(by_id[d]["status"] == "done" for d in deps):
        return "READY"
    return "BLOCKED"


def render_board_markdown(doc: dict[str, Any]) -> str:
    tasks = doc["tasks"]
    by_id = {t["id"]: t for t in tasks}
    lines = [
        "# Multi-Agent Task Board (`tasks/BOARD.md`)",
        "",
        f"> Project: `{doc['project']}` | Sprint: `{doc['sprint']}`",
        "> **Auto-generated from `tasks/tasks.json`**. Do not edit manually; "
        "Integrator updates via `python scripts/agent_ops.py complete <ID> --pr <NUM>`.",
        "",
        "## Live DAG Status",
        "",
        "| ID | State | Role | Depends On | PR | Title | Owned Paths |",
        "| :---: | :---: | :--- | :--- | :---: | :--- | :--- |",
    ]
    for t in tasks:
        eff = compute_effective_status(t, by_id)
        deps = ", ".join(t["depends_on"]) if t["depends_on"] else "—"
        pr_str = f"#{t['pr']}" if t.get("pr") else "—"
        paths = ", ".join(f"`{p}`" for p in t["owned_paths"])
        lines.append(
            f"| **{t['id']}** | `{eff}` | `{t['role']}` | {deps} | {pr_str} | {t['title']} | {paths} |"
        )

    lines.extend(["", "## Acceptance Criteria", ""])
    for t in tasks:
        eff = compute_effective_status(t, by_id)
        lines.append(f"### {t['id']} (`{eff}`): {t['title']}")
        for item in t["acceptance"]:
            lines.append(f"- {item}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _match_any_pattern(rel_path: str, patterns: list[str] | tuple[str, ...]) -> bool:
    norm = rel_path.replace("\\", "/")
    return any(fnmatch.fnmatch(norm, pat) for pat in patterns)


def check_dag_integrity(doc: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    tasks = doc.get("tasks", [])
    by_id: dict[str, dict[str, Any]] = {}
    for t in tasks:
        tid = t["id"]
        if tid in by_id:
            errors.append(f"Duplicate task ID: {tid}")
        by_id[tid] = t

    for t in tasks:
        for dep in t.get("depends_on", []):
            if dep not in by_id:
                errors.append(f"Task {t['id']} depends on unknown task {dep}")

    # Cycle detection via DFS
    visiting: set[str] = set()
    visited: set[str] = set()

    def dfs(tid: str) -> None:
        if tid in visiting:
            errors.append(f"Cycle detected in task DAG involving {tid}")
            return
        if tid in visited:
            return
        visiting.add(tid)
        for dep in by_id[tid].get("depends_on", []):
            if dep in by_id:
                dfs(dep)
        visiting.remove(tid)
        visited.add(tid)

    for tid in by_id:
        dfs(tid)

    # Check overlapping concrete file paths among tasks that can run in parallel (no dependency link)
    def has_path(src: str, dst: str) -> bool:
        stack = list(by_id[src].get("depends_on", []))
        seen: set[str] = set()
        while stack:
            cur = stack.pop()
            if cur == dst:
                return True
            if cur not in seen and cur in by_id:
                seen.add(cur)
                stack.extend(by_id[cur].get("depends_on", []))
        return False

    task_list = list(by_id.values())
    for i in range(len(task_list)):
        for j in range(i + 1, len(task_list)):
            a, b = task_list[i], task_list[j]
            if has_path(a["id"], b["id"]) or has_path(b["id"], a["id"]):
                continue
            overlap = set(a["owned_paths"]) & set(b["owned_paths"])
            if overlap:
                errors.append(
                    f"Parallel tasks {a['id']} and {b['id']} have overlapping owned_paths: {sorted(overlap)}"
                )
    return errors


def validate_handoff_file(task_id: str, handoffs_dir: Path = HANDOFFS_DIR) -> list[str]:
    matches = sorted(handoffs_dir.glob(f"{task_id}_*.md"))
    if not matches:
        return [f"Missing handoff file: expected handoffs/{task_id}_<slug>.md"]
    if len(matches) > 1:
        return [f"Multiple handoff files found for {task_id}: {[m.name for m in matches]}"]

    text = matches[0].read_text(encoding="utf-8")
    errors: list[str] = []
    for section in REQUIRED_HANDOFF_SECTIONS:
        if section not in text:
            errors.append(f"Handoff {matches[0].name} missing required section: {section}")
    return errors


def check_changed_files_scope(
    task: dict[str, Any],
    changed_files: list[str],
) -> list[str]:
    errors: list[str] = []
    tid = task["id"]
    allowed = list(task["owned_paths"]) + [f"handoffs/{tid}_*.md"]

    for raw_path in changed_files:
        path = raw_path.replace("\\", "/")
        if _match_any_pattern(path, FORBIDDEN_PATTERNS) and not path.endswith(".gitkeep"):
            errors.append(f"Forbidden artifact committed: {path}")
        if path in INTEGRATOR_ONLY_FILES and task["role"] != "role:integrator":
            errors.append(f"Worker PR cannot modify integrator-only file: {path}")
        elif not _match_any_pattern(path, allowed):
            errors.append(
                f"Out-of-scope file edited for {tid}: {path} (allowed: {allowed})"
            )
    return errors


def _git_lines(args: list[str], cwd: Path = ROOT) -> list[str]:
    proc = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def cmd_status() -> int:
    doc = load_tasks_doc()
    by_id = {t["id"]: t for t in doc["tasks"]}
    print(f"Project: {doc['project']} ({doc['sprint']})")
    print("-" * 88)
    for t in doc["tasks"]:
        eff = compute_effective_status(t, by_id)
        deps = ",".join(t["depends_on"]) if t["depends_on"] else "-"
        print(f"{t['id']:4s} [{eff:7s}] {t['role']:16s} deps={deps:16s} | {t['title']}")
    return 0


def cmd_next() -> int:
    doc = load_tasks_doc()
    by_id = {t["id"]: t for t in doc["tasks"]}
    ready = [t for t in doc["tasks"] if compute_effective_status(t, by_id) == "READY"]
    if not ready:
        print("No READY tasks right now (either all done or waiting on dependencies).")
        return 0
    print("Immediately claimable READY tasks:")
    for t in ready:
        print(f"  - {t['id']} ({t['role']}): {t['title']}")
        print(f"    owned_paths: {', '.join(t['owned_paths'])}")
    return 0


def cmd_sync_board() -> int:
    doc = load_tasks_doc()
    BOARD_FILE.write_text(render_board_markdown(doc), encoding="utf-8")
    print(f"Synced {BOARD_FILE.relative_to(ROOT)} from {TASKS_FILE.relative_to(ROOT)}.")
    return 0


def cmd_complete(task_id: str, pr_num: int) -> int:
    doc = load_tasks_doc()
    matched = [t for t in doc["tasks"] if t["id"] == task_id]
    if not matched:
        print(f"Unknown task ID: {task_id}", file=sys.stderr)
        return 1
    matched[0]["status"] = "done"
    matched[0]["pr"] = pr_num
    save_tasks_doc(doc)
    BOARD_FILE.write_text(render_board_markdown(doc), encoding="utf-8")
    print(f"Marked {task_id} as DONE (PR #{pr_num}) and updated tasks/BOARD.md.")
    return cmd_next()


def cmd_validate_repo() -> int:
    doc = load_tasks_doc()
    errors = check_dag_integrity(doc)

    expected_board = render_board_markdown(doc)
    if not BOARD_FILE.exists():
        errors.append("Missing tasks/BOARD.md (run: python scripts/agent_ops.py sync-board)")
    elif BOARD_FILE.read_text(encoding="utf-8") != expected_board:
        errors.append("tasks/BOARD.md is out of sync with tasks/tasks.json (run sync-board)")

    tracked = _git_lines(["ls-files"])
    for rel in tracked:
        norm = rel.replace("\\", "/")
        if _match_any_pattern(norm, FORBIDDEN_PATTERNS) and not norm.endswith(".gitkeep"):
            errors.append(f"Forbidden file tracked by Git: {norm}")
        full = ROOT / norm
        if full.exists() and full.stat().st_size > MAX_TRACKED_FILE_BYTES:
            errors.append(f"Tracked file exceeds 5MB limit ({full.stat().st_size} bytes): {norm}")

    if errors:
        print("Repository validation FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("Repository validation PASSED.")
    return 0


def cmd_verify_pr(task_id: str, base_ref: str, skip_tests: bool) -> int:
    doc = load_tasks_doc()
    by_id = {t["id"]: t for t in doc["tasks"]}
    if task_id not in by_id:
        print(f"Unknown task ID: {task_id}", file=sys.stderr)
        return 1

    task = by_id[task_id]
    errors: list[str] = []
    errors.extend(validate_handoff_file(task_id))

    changed = _git_lines(["diff", "--name-only", f"{base_ref}...HEAD"])
    untracked = _git_lines(["ls-files", "--others", "--exclude-standard"])
    all_changed = sorted(set(changed + untracked))
    if all_changed:
        errors.extend(check_changed_files_scope(task, all_changed))
    else:
        print(f"[warn] No git diff detected against {base_ref}; checked handoff file only.")

    if not skip_tests:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
            cwd=str(ROOT),
            check=False,
        )
        if proc.returncode != 0:
            errors.append("Unit tests failed.")

    if errors:
        print(f"PR verification FAILED for {task_id}:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"PR verification PASSED for {task_id}. Ready to open/merge PR!")
    return 0


def cmd_bootstrap_issues(dry_run: bool) -> int:
    doc = load_tasks_doc()
    by_id = {t["id"]: t for t in doc["tasks"]}
    labels = [
        ("status:open", "0e8a16", "Unclaimed task"),
        ("status:claimed", "fbca04", "Claimed by a worker agent"),
        ("status:in-review", "1d76db", "PR opened, waiting for Integrator"),
        ("status:done", "5319e7", "Merged into main"),
        ("blocked", "d93f0b", "Waiting on dependency or escalation"),
        ("role:sim", "c2e0c6", "Simulator & data"),
        ("role:controller", "bfdadc", "Q1 prompts & Q3 controller"),
        ("role:modeling", "d4c5f9", "Qwen3-4B training & inference"),
        ("role:eval", "fef2c0", "Metrics, bootstrap & report"),
        ("role:integrator", "f9d0c4", "Merge manager & release run"),
    ]
    cmds: list[list[str]] = []
    for name, color, desc in labels:
        cmds.append(["gh", "label", "create", name, "--color", color, "--description", desc, "--force"])

    for t in doc["tasks"]:
        eff = compute_effective_status(t, by_id)
        status_label = "status:open" if eff == "READY" else "blocked"
        deps = ", ".join(t["depends_on"]) if t["depends_on"] else "None"
        body = (
            f"**Task ID**: `{t['id']}`\n"
            f"**Depends On**: {deps}\n\n"
            f"### Owned Paths\n"
            + "\n".join(f"- `{p}`" for p in t["owned_paths"])
            + "\n\n### Acceptance Criteria\n"
            + "\n".join(f"- [ ] {a}" for a in t["acceptance"])
            + "\n\nFollow `AGENTS.md` to claim, implement, write `handoffs/"
            + f"{t['id']}_<slug>.md`, and open a PR."
        )
        cmds.append(
            [
                "gh",
                "issue",
                "create",
                "--title",
                f"[{t['id']}] {t['title']}",
                "--label",
                f"{status_label},{t['role']}",
                "--body",
                body,
            ]
        )

    if dry_run:
        for c in cmds:
            print(" ".join(c[:6]), "...")
        print(f"(dry-run: {len(cmds)} gh commands prepared)")
        return 0

    for c in cmds:
        proc = subprocess.run(c, cwd=str(ROOT), check=False)
        if proc.returncode != 0:
            print(f"Command failed: {' '.join(c[:4])}", file=sys.stderr)
            return proc.returncode
    print("Bootstrapped all GitHub labels and task issues.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Multi-agent GitHub collaboration CLI.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show full task DAG status")
    sub.add_parser("next", help="List immediately claimable READY tasks")
    sub.add_parser("sync-board", help="Regenerate tasks/BOARD.md from tasks/tasks.json")
    sub.add_parser("validate-repo", help="Run repository & DAG integrity checks (used by CI)")

    p_verify = sub.add_parser("verify-pr", help="Verify handoff, file ownership, and tests before PR")
    p_verify.add_argument("--task", required=True, help="Task ID (e.g., T01)")
    p_verify.add_argument("--base", default="main", help="Base git ref (default: main)")
    p_verify.add_argument("--skip-tests", action="store_true", help="Skip unit test run")

    p_done = sub.add_parser("complete", help="[Integrator] Mark task done after PR merge")
    p_done.add_argument("task_id", help="Task ID (e.g., T01)")
    p_done.add_argument("--pr", type=int, required=True, help="Merged PR number")

    p_boot = sub.add_parser("bootstrap-issues", help="Create GitHub labels and Issues via gh CLI")
    p_boot.add_argument("--dry-run", action="store_true", help="Preview commands without running gh")

    args = parser.parse_args()
    if args.cmd == "status":
        return cmd_status()
    if args.cmd == "next":
        return cmd_next()
    if args.cmd == "sync-board":
        return cmd_sync_board()
    if args.cmd == "validate-repo":
        return cmd_validate_repo()
    if args.cmd == "verify-pr":
        return cmd_verify_pr(args.task, args.base, args.skip_tests)
    if args.cmd == "complete":
        return cmd_complete(args.task_id, args.pr)
    if args.cmd == "bootstrap-issues":
        return cmd_bootstrap_issues(args.dry_run)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
