"""Score a completed run directory: writes summary.csv, paired.csv, updates.csv, and report.html."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from woc.eval.bootstrap import paired_family_bootstrap
from woc.eval.metrics import compute_family_inference_metrics
from woc.eval.report import build_offline_html_report
from woc.modeling.infer import load_jsonl

DEFAULT_PAIRS: tuple[tuple[str, str], ...] = (
    ("IS", "RS"),
    ("IS", "IH"),
    ("IS", "MS"),
    ("IS", "direct"),
    ("IS", "multi"),
    ("RS", "RH"),
    ("IH", "RH"),
    ("multi", "direct"),
)


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    cols = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def _load_episodes_csv(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                {
                    "policy": row["policy"],
                    "family_id": int(row["family_id"]),
                    "true_state": row["true_state"],
                    "first_action": row["first_action"],
                    "final_decision": row["final_decision"],
                    "asked": int(row["asked"]),
                    "offered_cart": int(row["offered_cart"]),
                    "helped_box": row["helped_box"],
                    "wrong_help": int(row["wrong_help"]),
                    "picked_box": row["picked_box"],
                    "success": int(row["success"]),
                    "cost": float(row["cost"]),
                    "net_utility": float(row["net_utility"]),
                }
            )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute summary.csv, paired.csv, and report.html.")
    parser.add_argument("--data-dir", required=True, help="e.g., data/data-v1-prelim")
    parser.add_argument("--run-dir", required=True, help="e.g., runs/prelim_s17")
    parser.add_argument("--split", default="test", choices=["val", "test"])
    parser.add_argument("--out-dir", required=True, help="e.g., results/prelim_s17")
    parser.add_argument("--resamples", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=17)
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    run_dir = Path(args.run_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    eval_samples = load_jsonl(data_dir / f"{args.split}_eval.jsonl")
    episodes_rows = _load_episodes_csv(run_dir / "episodes.csv")

    # Group closed-loop metrics by policy and family
    cl_by_policy_fam: dict[str, dict[int, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for ep in episodes_rows:
        cl_by_policy_fam[ep["policy"]][ep["family_id"]].append(ep)

    fam_inf_by_policy: dict[str, dict[int, dict[str, float]]] = {}
    updates_for_report: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []

    candidate_policies = ["direct", "multi", "IS", "RS", "IH", "RH", "MS"]
    for pname in candidate_policies:
        pred_file = run_dir / f"preds_{pname}_{args.split}.jsonl"
        if not pred_file.exists():
            continue
        preds_list = load_jsonl(pred_file)
        preds_by_id = {str(r["sample_id"]): r["probs"] for r in preds_list}
        fam_m, overall, upd_rows = compute_family_inference_metrics(eval_samples, preds_by_id)
        fam_inf_by_policy[pname] = fam_m
        if pname == "IS" or (not updates_for_report and pname == "multi"):
            updates_for_report = upd_rows

        row: dict[str, Any] = {"policy": pname, **overall}
        if pname in cl_by_policy_fam:
            fams = sorted(cl_by_policy_fam[pname].keys())
            row["cl_success"] = sum(
                sum(e["success"] for e in cl_by_policy_fam[pname][f]) / len(cl_by_policy_fam[pname][f])
                for f in fams
            ) / len(fams)
            row["cl_wrong_help"] = sum(
                sum(e["wrong_help"] for e in cl_by_policy_fam[pname][f]) / len(cl_by_policy_fam[pname][f])
                for f in fams
            ) / len(fams)
            row["cl_ask"] = sum(
                sum(e["asked"] for e in cl_by_policy_fam[pname][f]) / len(cl_by_policy_fam[pname][f])
                for f in fams
            ) / len(fams)
            row["cl_cart"] = sum(
                sum(e["offered_cart"] for e in cl_by_policy_fam[pname][f]) / len(cl_by_policy_fam[pname][f])
                for f in fams
            ) / len(fams)
            row["cl_cost"] = sum(
                sum(e["cost"] for e in cl_by_policy_fam[pname][f]) / len(cl_by_policy_fam[pname][f])
                for f in fams
            ) / len(fams)
            row["cl_net_utility"] = sum(
                sum(e["net_utility"] for e in cl_by_policy_fam[pname][f]) / len(cl_by_policy_fam[pname][f])
                for f in fams
            ) / len(fams)
        summary_rows.append(row)

    # Also add non-LLM closed-loop baselines to summary table
    for bname in ("oracle_ref", "always_offer", "ask_first", "goal_only"):
        if bname not in cl_by_policy_fam:
            continue
        fams = sorted(cl_by_policy_fam[bname].keys())
        summary_rows.append(
            {
                "policy": bname,
                "n_families": float(len(fams)),
                "D": "",
                "brier": "",
                "kl": "",
                "update_err": "",
                "diag_n": "",
                "B_excess": "",
                "L_shortfall": "",
                "cl_success": sum(
                    sum(e["success"] for e in cl_by_policy_fam[bname][f]) / len(cl_by_policy_fam[bname][f])
                    for f in fams
                ) / len(fams),
                "cl_wrong_help": sum(
                    sum(e["wrong_help"] for e in cl_by_policy_fam[bname][f]) / len(cl_by_policy_fam[bname][f])
                    for f in fams
                ) / len(fams),
                "cl_ask": sum(
                    sum(e["asked"] for e in cl_by_policy_fam[bname][f]) / len(cl_by_policy_fam[bname][f])
                    for f in fams
                ) / len(fams),
                "cl_cart": sum(
                    sum(e["offered_cart"] for e in cl_by_policy_fam[bname][f]) / len(cl_by_policy_fam[bname][f])
                    for f in fams
                ) / len(fams),
                "cl_cost": sum(
                    sum(e["cost"] for e in cl_by_policy_fam[bname][f]) / len(cl_by_policy_fam[bname][f])
                    for f in fams
                ) / len(fams),
                "cl_net_utility": sum(
                    sum(e["net_utility"] for e in cl_by_policy_fam[bname][f]) / len(cl_by_policy_fam[bname][f])
                    for f in fams
                ) / len(fams),
            }
        )

    # Paired family-level bootstrap table
    paired_rows: list[dict[str, Any]] = []
    for left, right in DEFAULT_PAIRS:
        if left in fam_inf_by_policy and right in fam_inf_by_policy:
            for metric in ("D", "brier", "kl"):
                res = paired_family_bootstrap(
                    {f: m[metric] for f, m in fam_inf_by_policy[left].items()},
                    {f: m[metric] for f, m in fam_inf_by_policy[right].items()},
                    n_resamples=args.resamples,
                    seed=args.seed,
                )
                paired_rows.append({"comparison": f"{left} - {right}", "metric": metric, **res})
        if left in cl_by_policy_fam and right in cl_by_policy_fam:
            left_net = {
                f: sum(e["net_utility"] for e in eps) / len(eps)
                for f, eps in cl_by_policy_fam[left].items()
            }
            right_net = {
                f: sum(e["net_utility"] for e in eps) / len(eps)
                for f, eps in cl_by_policy_fam[right].items()
            }
            res = paired_family_bootstrap(
                left_net, right_net, n_resamples=args.resamples, seed=args.seed
            )
            paired_rows.append({"comparison": f"{left} - {right}", "metric": "cl_net_utility", **res})

    _write_csv(out_dir / "summary.csv", summary_rows)
    _write_csv(out_dir / "paired.csv", paired_rows)
    if updates_for_report:
        _write_csv(
            out_dir / "updates.csv",
            [{k: v for k, v in u.items() if k not in ("step2_text", "step3_text")} for u in updates_for_report],
        )

    report_path = build_offline_html_report(
        summary_rows=summary_rows,
        paired_rows=paired_rows,
        updates_rows=updates_for_report,
        episodes_rows=episodes_rows,
        out_html=out_dir / "report.html",
    )
    print(json.dumps({"summary_rows": len(summary_rows), "paired_rows": len(paired_rows), "report": str(report_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
