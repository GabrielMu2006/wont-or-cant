"""CLI to train one LoRA group (IS/RS/IH/RH/MS) or benchmark GPU throughput."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from woc.modeling.train import estimate_total_hours, train_lora_group
from woc.tracking import save_run_record


def main() -> int:
    parser = argparse.ArgumentParser(description="Train one LoRA condition under equal token budget.")
    parser.add_argument("--config", default="configs/train_base.yaml")
    parser.add_argument("--group", required=True, choices=["IS", "RS", "IH", "RH", "MS"])
    parser.add_argument("--data-dir", required=True, help="e.g., data/data-v1-prelim")
    parser.add_argument("--out-adapter", required=True, help="Output checkpoint directory")
    parser.add_argument("--result-dir", default=None, help="Optional results/<exp_id> dir for record.json")
    parser.add_argument("--tokens", type=int, default=None, help="Override token_budget")
    parser.add_argument("--seed", type=int, default=None, help="Override seed")
    parser.add_argument("--local", default=None, help="Local pretrained Qwen3-4B directory")
    parser.add_argument("--batch", type=int, default=None, help="Override per_device_batch_size")
    args = parser.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    train_jsonl = Path(args.data_dir) / f"train_{args.group}.jsonl"
    stats = train_lora_group(
        group=args.group,
        train_jsonl=train_jsonl,
        adapter_out_dir=Path(args.out_adapter),
        cfg=cfg,
        token_budget_override=args.tokens,
        seed_override=args.seed,
        local_model_dir=args.local,
        per_device_batch_override=args.batch,
    )
    print(json.dumps(stats, indent=2))

    if args.result_dir:
        exp_id = Path(args.result_dir).name
        save_run_record(
            args.result_dir,
            exp_id=exp_id,
            group=args.group,
            seed=stats["seed"],
            data_version=str(cfg.get("data_version", "unknown")),
            config_path=args.config,
            token_budget=stats["token_budget"],
            actual_tokens=stats["actual_tokens"],
            tracker_url=stats.get("tracker_url"),
            metrics={"final_avg_loss": stats["final_avg_loss"], "tokens_per_sec": stats["tokens_per_sec"]},
        )

    est = estimate_total_hours(stats["tokens_per_sec"], infer_samples_per_sec=20.0, token_budget=stats["token_budget"])
    print(f"[info] Estimated 5-group full run time at current train speed: ~{est:.2f} hours")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
