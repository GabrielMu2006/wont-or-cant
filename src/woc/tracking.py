"""Experiment provenance tracking: generates results/<exp_id>/record.json."""

from __future__ import annotations

import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping


def get_git_info(repo_dir: Path | str | None = None) -> dict[str, Any]:
    """Return current git commit hash, branch, and dirty flag."""
    cwd = str(repo_dir) if repo_dir is not None else None

    def _run(args: list[str]) -> str:
        proc = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.stdout.strip() if proc.returncode == 0 else "unknown"

    commit = _run(["git", "rev-parse", "--short=10", "HEAD"])
    branch = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    status = _run(["git", "status", "--porcelain"])
    return {
        "git_commit": commit,
        "git_branch": branch,
        "git_dirty": bool(status) if status != "unknown" else None,
    }


def save_run_record(
    output_dir: Path | str,
    *,
    exp_id: str,
    group: str,
    seed: int,
    data_version: str,
    config_path: str,
    metrics: Mapping[str, Any],
    token_budget: int | None = None,
    actual_tokens: int | None = None,
    tracker_url: str | None = None,
    extra: Mapping[str, Any] | None = None,
    repo_dir: Path | str | None = None,
) -> Path:
    """Write an auditable record.json under `output_dir` (e.g. results/<exp_id>)."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    payload: dict[str, Any] = {
        "exp_id": exp_id,
        "group": group,
        "seed": seed,
        "data_version": data_version,
        "config_path": config_path,
        "token_budget": token_budget,
        "actual_tokens": actual_tokens,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "tracker_url": tracker_url,
        **get_git_info(repo_dir=repo_dir),
        "metrics": dict(metrics),
    }
    if extra:
        payload["extra"] = dict(extra)

    record_file = out_path / "record.json"
    record_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return record_file
