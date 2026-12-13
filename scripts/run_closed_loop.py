"""CLI to run Q3 closed-loop evaluation for a model prediction file or reference baseline."""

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
from woc.sim.planner import PlannerConfig


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Q3 closed-loop evaluation.")
    parser.add_argument("--sim-config", default="configs/sim_v1.yaml")
    parser.add_argument("--ctrl-config", default="configs/controller_v1.yaml")
    parser.add_argument("--data-dir", required=True, help="e.g., data/data-v1-prelim")
    parser.add_argument("--split", default="test", choices=["val", "test"])
    parser.add_argument("--policy-name", required=True, help="e.g., IS, direct, oracle_ref")
    parser.add_argument(
        "--mode",
        default="model",
        choices=["model", "oracle_ref", "goal_only", "always_offer", "ask_first"],
    )
    parser.add_argument("--preds", default=None, help="Path to preds_<split>.jsonl")
    parser.add_argument("--out-csv", required=True, help="Output episodes CSV path")
    args = parser.parse_args()

    sim_cfg = yaml.safe_load(Path(args.sim_config).read_text(encoding="utf-8"))
    ctrl_raw = yaml.safe_load(Path(args.ctrl_config).read_text(encoding="utf-8"))
    planner_cfg = PlannerConfig.from_mapping(sim_cfg["planner"])
    ctrl_cfg = ControllerConfig.from_mapping(ctrl_raw)

    data_dir = Path(args.data_dir)
    samples_path = data_dir / f"{args.split}_eval.jsonl"
    layouts = load_test_layouts(data_dir, split=args.split)
    samples_idx = index_samples(samples_path)
    preds_idx = (
        index_predictions(Path(args.preds), samples_path) if args.preds else None
    )

    episodes, summary = evaluate_policy_closed_loop(
        policy_name=args.policy_name,
        test_layouts=layouts,
        test_samples_by_key=samples_idx,
        preds_by_key=preds_idx,
        planner_cfg=planner_cfg,
        ctrl_cfg=ctrl_cfg,
        sim_seed=int(sim_cfg.get("seed", 17)),
        mode=args.mode,
    )
    write_episodes_csv(Path(args.out_csv), episodes)
    print(json.dumps({"policy": args.policy_name, **summary}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
