"""Resume-safe batch runner for full Preliminary suite (supports --backend hf on 4090 or --backend mock on CPU)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from woc.controller.closed_loop import (
    evaluate_policy_closed_loop,
    index_predictions,
    index_samples,
    load_test_layouts,
    write_episodes_csv,
)
from woc.controller.policy import ControllerConfig
from woc.modeling.infer import load_jsonl, run_hf_inference, run_mock_inference, write_jsonl
from woc.modeling.train import train_lora_group
from woc.sim.planner import PlannerConfig
from woc.tracking import save_run_record

PLANS: dict[str, list[str]] = {
    "five": ["IS", "RS", "IH", "RH", "MS"],
    "four": ["IS", "RS", "IH", "RH"],
    "pair": ["IS", "RS"],
    "base": [],
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Resume-safe batch experiment runner.")
    parser.add_argument("--plan", default="five", choices=list(PLANS.keys()))
    parser.add_argument("--backend", default="hf", choices=["hf", "mock"])
    parser.add_argument("--sim-config", default="configs/sim_v1.yaml")
    parser.add_argument("--train-config", default="configs/train_base.yaml")
    parser.add_argument("--ctrl-config", default="configs/controller_v1.yaml")
    parser.add_argument("--data-dir", required=True, help="e.g., data/data-v1-prelim")
    parser.add_argument("--split", default="test", choices=["val", "test"])
    parser.add_argument("--tokens", type=int, default=800000)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--local", default=None, help="Local Qwen3-4B directory")
    parser.add_argument("--batch", type=int, default=None, help="Per-device train batch size")
    parser.add_argument("--eval-batch", type=int, default=8, help="Eval batch size")
    parser.add_argument("--out", default="runs/prelim_s17", help="Run working directory")
    parser.add_argument("--results-dir", default="results/prelim_s17", help="Tracked lightweight results dir")
    args = parser.parse_args()

    sim_cfg = yaml.safe_load(Path(args.sim_config).read_text(encoding="utf-8"))
    train_cfg = yaml.safe_load(Path(args.train_config).read_text(encoding="utf-8"))
    ctrl_raw = yaml.safe_load(Path(args.ctrl_config).read_text(encoding="utf-8"))

    data_dir = Path(args.data_dir)
    out_dir = Path(args.out)
    results_dir = Path(args.results_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)

    eval_jsonl = data_dir / f"{args.split}_eval.jsonl"
    eval_samples = load_jsonl(eval_jsonl)
    model_path = args.local or train_cfg.get("local_model_dir") or train_cfg["model_name"]

    plan_meta = {
        "plan": args.plan,
        "backend": args.backend,
        "split": args.split,
        "tokens": args.tokens,
        "seed": args.seed,
        "groups": PLANS[args.plan],
        "data_dir": str(data_dir),
    }
    (out_dir / "plan.json").write_text(json.dumps(plan_meta, indent=2) + "\n", encoding="utf-8")

    # 1. Zero-shot baselines: direct & multi
    for zs_mode in ("direct", "multi"):
        pred_path = out_dir / f"preds_{zs_mode}_{args.split}.jsonl"
        if pred_path.exists():
            print(f"[skip] {pred_path} already exists.")
            continue
        print(f"[run] Zero-shot inference: {zs_mode} ({args.backend})")
        if args.backend == "mock":
            preds = run_mock_inference(eval_samples, profile=zs_mode, seed=args.seed)
        else:
            preds, _ = run_hf_inference(
                eval_samples,
                model_path=model_path,
                adapter_path=None,
                prompt_mode=zs_mode,
                batch_size=args.eval_batch,
                dtype_name=str(train_cfg["training"].get("dtype", "bfloat16")),
            )
        write_jsonl(pred_path, preds)

    # 2. Fine-tuned groups (resume-safe)
    for group in PLANS[args.plan]:
        adapter_dir = out_dir / "adapters" / group
        pred_path = out_dir / f"preds_{group}_{args.split}.jsonl"
        if pred_path.exists():
            print(f"[skip] {group} already completed ({pred_path}).")
            continue

        if args.backend == "mock":
            print(f"[run] Mock group: {group}")
            preds = run_mock_inference(eval_samples, profile=group, seed=args.seed)
            write_jsonl(pred_path, preds)
            save_run_record(
                results_dir / group,
                exp_id=f"{group}_mock_s{args.seed}",
                group=group,
                seed=args.seed,
                data_version=str(sim_cfg.get("data_version", "unknown")),
                config_path=args.train_config,
                token_budget=args.tokens,
                actual_tokens=args.tokens,
                metrics={"backend": "mock"},
            )
        else:
            if not (adapter_dir / "train_stats.json").exists():
                print(f"[run] Training LoRA group: {group}")
                stats = train_lora_group(
                    group=group,
                    train_jsonl=data_dir / f"train_{group}.jsonl",
                    adapter_out_dir=adapter_dir,
                    cfg=train_cfg,
                    token_budget_override=args.tokens,
                    seed_override=args.seed,
                    local_model_dir=args.local,
                    per_device_batch_override=args.batch,
                )
                save_run_record(
                    results_dir / group,
                    exp_id=f"{group}_tok{args.tokens}_s{args.seed}",
                    group=group,
                    seed=args.seed,
                    data_version=str(sim_cfg.get("data_version", "unknown")),
                    config_path=args.train_config,
                    token_budget=stats["token_budget"],
                    actual_tokens=stats["actual_tokens"],
                    tracker_url=stats.get("tracker_url"),
                    metrics={
                        "final_avg_loss": stats["final_avg_loss"],
                        "tokens_per_sec": stats["tokens_per_sec"],
                    },
                )
            print(f"[run] Evaluating LoRA group: {group}")
            preds, _ = run_hf_inference(
                eval_samples,
                model_path=model_path,
                adapter_path=str(adapter_dir),
                prompt_mode="train",
                batch_size=args.eval_batch,
                dtype_name=str(train_cfg["training"].get("dtype", "bfloat16")),
            )
            write_jsonl(pred_path, preds)

    # 3. Closed-loop evaluation for all models + 4 reference baselines
    planner_cfg = PlannerConfig.from_mapping(sim_cfg["planner"])
    ctrl_cfg = ControllerConfig.from_mapping(ctrl_raw)
    layouts = load_test_layouts(data_dir, split=args.split)
    samples_idx = index_samples(eval_jsonl)
    sim_seed = int(sim_cfg.get("seed", 17))

    all_episodes: list[dict] = []
    policies = ["direct", "multi", *PLANS[args.plan]]
    for pname in policies:
        p_idx = index_predictions(out_dir / f"preds_{pname}_{args.split}.jsonl", eval_jsonl)
        eps, summ = evaluate_policy_closed_loop(
            policy_name=pname,
            test_layouts=layouts,
            test_samples_by_key=samples_idx,
            preds_by_key=p_idx,
            planner_cfg=planner_cfg,
            ctrl_cfg=ctrl_cfg,
            sim_seed=sim_seed,
            mode="model",
        )
        all_episodes.extend(eps)
        print(f"[closed-loop:{pname:12s}] success={summ['success_rate']:.3f} wrong={summ['wrong_help_rate']:.3f} net={summ['net_utility']:.3f}")

    # Reference baselines (oracle_ref, always_offer, ask_first, goal_only using IS or multi)
    ref_model = "IS" if "IS" in policies else "multi"
    ref_preds_idx = index_predictions(out_dir / f"preds_{ref_model}_{args.split}.jsonl", eval_jsonl)
    for b_name, b_mode, b_preds in [
        ("oracle_ref", "oracle_ref", None),
        ("always_offer", "always_offer", None),
        ("ask_first", "ask_first", ref_preds_idx),
        ("goal_only", "goal_only", ref_preds_idx),
    ]:
        eps, summ = evaluate_policy_closed_loop(
            policy_name=b_name,
            test_layouts=layouts,
            test_samples_by_key=samples_idx,
            preds_by_key=b_preds,
            planner_cfg=planner_cfg,
            ctrl_cfg=ctrl_cfg,
            sim_seed=sim_seed,
            mode=b_mode,
        )
        all_episodes.extend(eps)
        print(f"[closed-loop:{b_name:12s}] success={summ['success_rate']:.3f} wrong={summ['wrong_help_rate']:.3f} net={summ['net_utility']:.3f}")

    write_episodes_csv(out_dir / "episodes.csv", all_episodes)
    print(f"[done] All episodes saved to {out_dir / 'episodes.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
