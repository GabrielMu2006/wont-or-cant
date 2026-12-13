"""Push / pull versioned datasets and LoRA adapters for cloud GPU rental workflows.

Supports a private Hugging Face Dataset repo (works with HF_ENDPOINT=https://hf-mirror.com).

Examples:
    # Set token once per cloud machine:
    #   export HF_TOKEN=hf_xxx
    #   export HF_ENDPOINT=https://hf-mirror.com

    python scripts/sync_artifacts.py push-data --version data-v1-prelim --repo my-org/woc-artifacts
    python scripts/sync_artifacts.py pull-data --version data-v1-prelim --repo my-org/woc-artifacts
    python scripts/sync_artifacts.py push-adapter --name is_s17 --repo my-org/woc-artifacts
    python scripts/sync_artifacts.py pull-adapter --name is_s17 --repo my-org/woc-artifacts
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path


def _require_hf():
    try:
        from huggingface_hub import HfApi, snapshot_download
    except ImportError as exc:
        raise SystemExit(
            "huggingface-hub is required. Install with: pip install -e '.[cpu]'"
        ) from exc
    return HfApi, snapshot_download


def push_folder(repo_id: str, local_dir: Path, path_in_repo: str) -> None:
    HfApi, _ = _require_hf()
    if not local_dir.exists():
        raise SystemExit(f"Local directory does not exist: {local_dir}")
    token = os.environ.get("HF_TOKEN")
    api = HfApi(token=token)
    print(f"[sync] Uploading {local_dir} -> hf://datasets/{repo_id}/{path_in_repo}")
    api.upload_folder(
        folder_path=str(local_dir),
        path_in_repo=path_in_repo,
        repo_id=repo_id,
        repo_type="dataset",
    )
    print("[sync] Upload complete.")


def pull_folder(repo_id: str, repo_root: Path, path_in_repo: str) -> None:
    _, snapshot_download = _require_hf()
    token = os.environ.get("HF_TOKEN")
    target_dir = repo_root / path_in_repo
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    print(f"[sync] Downloading hf://datasets/{repo_id}/{path_in_repo} -> {target_dir}")
    snapshot_download(
        repo_id=repo_id,
        repo_type="dataset",
        allow_patterns=[f"{path_in_repo}/**"],
        local_dir=str(repo_root),
        token=token,
    )
    print("[sync] Download complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync versioned datasets and LoRA adapters.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name, arg_flag, help_text in [
        ("push-data", "--version", "Dataset version under data/<version>"),
        ("pull-data", "--version", "Dataset version under data/<version>"),
        ("push-adapter", "--name", "Adapter folder name under checkpoints/<name>"),
        ("pull-adapter", "--name", "Adapter folder name under checkpoints/<name>"),
    ]:
        p = sub.add_parser(name)
        p.add_argument(arg_flag, required=True, help=help_text)
        p.add_argument(
            "--repo",
            default=os.environ.get("WOC_ARTIFACT_REPO"),
            required=not bool(os.environ.get("WOC_ARTIFACT_REPO")),
            help="Private HF dataset repo id (or set WOC_ARTIFACT_REPO)",
        )

    args = parser.parse_args()
    root = Path.cwd()

    if args.cmd == "push-data":
        push_folder(args.repo, root / "data" / args.version, f"data/{args.version}")
    elif args.cmd == "pull-data":
        pull_folder(args.repo, root, f"data/{args.version}")
    elif args.cmd == "push-adapter":
        push_folder(args.repo, root / "checkpoints" / args.name, f"checkpoints/{args.name}")
    elif args.cmd == "pull-adapter":
        pull_folder(args.repo, root, f"checkpoints/{args.name}")


if __name__ == "__main__":
    main()
