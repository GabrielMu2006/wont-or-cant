"""Validate a run and export family-level metrics, diagnostics and an offline report."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from itertools import product
from pathlib import Path
from typing import Any

from woc.eval.bootstrap import paired_family_bootstrap
from woc.eval.metrics import compute_family_inference_metrics, failure_reason, summarize_updates
from woc.eval.report import build_offline_html_report, export_paper
from woc.modeling.infer import load_jsonl
from woc.schema import (
    CANONICAL_STATES,
    VALID_CART_TIMINGS,
    VALID_STEPS,
    validate_prediction_record,
    validate_prefix_sample,
)
from woc.tracking import save_run_record

OOD_SPLITS = ("ood_terrain", "ood_rewrite")
MODELS = ("direct", "multi", "IS", "RS", "IH", "RH", "MS")
REFERENCES = ("oracle_ref", "always_offer", "ask_first", "goal_only")
DEFAULT_PAIRS = (
    ("IS", "RS"),
    ("IS", "IH"),
    ("IS", "MS"),
    ("IS", "direct"),
    ("IS", "multi"),
    ("RS", "RH"),
    ("IH", "RH"),
    ("multi", "direct"),
)
CL_FIELDS = {
    "cl_success": "success",
    "cl_wrong_help": "wrong_help",
    "cl_ask": "asked",
    "cl_cart": "offered_cart",
    "cl_cost": "cost",
    "cl_net_utility": "net_utility",
}
Row = dict[str, Any]


def _write_csv(path: Path, rows: list[Row], fields: tuple[str, ...] = ()) -> None:
    # Overwrite even an empty table on rerun, so an old failure cannot survive a clean run.
    with path.open("w", encoding="utf-8", newline="") as f:
        if fields or rows:
            writer = csv.DictWriter(f, fieldnames=fields or tuple(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def _evaluation_samples(data_dir: Path, split: str, manifest: Row) -> dict[str, Row]:
    samples: dict[str, Row] = {}
    keys = set()
    for row in load_jsonl(data_dir / f"{split}_eval.jsonl"):
        validate_prefix_sample(row)
        sid = row["sample_id"]
        if row["split"] != split or row["condition"] != "eval":
            raise ValueError(f"{sid}: expected {split} evaluation sample")
        key = (row["family_id"], row["true_state"], row["cart_timing"], row["step"])
        if sid in samples or key in keys:
            raise ValueError(f"Duplicate evaluation sample {sid} or prefix {key}")
        keys.add(key)
        samples[sid] = row
    families = {r["family_id"] for r in samples.values()}
    expected = set(product(families, CANONICAL_STATES, VALID_CART_TIMINGS, VALID_STEPS))
    if not samples or keys != expected:
        raise ValueError(
            f"Incomplete {split} evaluation data. Missing {sorted(expected - keys)[:3]}"
        )
    if manifest:
        # Rewrites use the same layouts as test. The generator only lists their row count.
        counts = manifest["families"]
        layout_split = "test" if split == "ood_rewrite" and split not in counts else split
        if len(families) != counts[layout_split]:
            raise ValueError(f"{split} family count does not match manifest.json")
        expected_rows = manifest.get("counts", {}).get(f"{split}_eval")
        if expected_rows is not None and len(samples) != expected_rows:
            raise ValueError(f"{split} sample count does not match manifest.json")
    return samples


def _predictions(path: Path, samples: dict[str, Row]) -> dict[str, list[float]]:
    by_id = {}
    for index, row in enumerate(load_jsonl(path), 1):
        try:
            validate_prediction_record(row)
        except ValueError as exc:
            raise ValueError(f"{path.name}: record {index}: {exc}") from exc
        sid = row["sample_id"]
        if sid in by_id:
            raise ValueError(f"{path.name}: duplicate prediction {sid}")
        if sid not in samples:
            raise ValueError(f"{path.name}: unknown sample {sid}")
        for key in ("family_id", "cart_timing", "step", "split"):
            if key in row and row[key] != samples[sid][key]:
                raise ValueError(f"{path.name}: {sid} has mismatched {key}")
        by_id[sid] = row["probs"]  # Already canonical in the stored predictions.
    missing = samples.keys() - by_id.keys()
    if missing:
        raise ValueError(f"{path.name}: missing {len(missing)} predictions, e.g. {min(missing)}")
    return by_id


def _load_episodes_csv(path: Path, expected: set[tuple[int, str]]) -> list[Row]:
    if not path.exists():
        return []
    rows: list[Row] = []
    seen = defaultdict(set)
    with path.open(encoding="utf-8", newline="") as f:
        for line, ep in enumerate(csv.DictReader(f), 2):
            where = f"{path.name}:{line}"
            policy = ep["policy"]
            ep["family_id"] = int(ep["family_id"])
            key = (ep["family_id"], ep["true_state"])
            if not policy or key not in expected or key in seen[policy]:
                raise ValueError(f"{where}: unexpected or duplicate episode {policy} {key}")
            seen[policy].add(key)
            for name in ("success", "asked", "offered_cart", "wrong_help"):
                ep[name] = int(ep[name])
                if ep[name] not in (0, 1):
                    raise ValueError(f"{where}: invalid {name}")
            ep["cost"] = float(ep["cost"])
            ep["net_utility"] = float(ep["net_utility"])
            preferred = ep["true_state"][0]
            if ep["picked_box"] not in ("A", "B", "TIMEOUT") or ep["success"] != (
                ep["picked_box"] == preferred
            ):
                raise ValueError(f"{where}: picked_box contradicts success")
            if ep["helped_box"] not in ("", "A", "B") or ep["wrong_help"] != (
                bool(ep["helped_box"]) and ep["helped_box"] != preferred
            ):
                raise ValueError(f"{where}: helped_box contradicts wrong_help")
            if ep["helped_box"] and ep["helped_box"] != ep["picked_box"]:
                raise ValueError(f"{where}: helped_box contradicts picked_box")
            if not (0 <= ep["cost"] < math.inf) or not math.isclose(
                ep["net_utility"], ep["success"] - ep["cost"], abs_tol=1e-6
            ):
                raise ValueError(f"{where}: expected net_utility = success - cost")
            rows.append(ep)
    if not rows:
        raise ValueError("Empty episodes.csv")
    for policy, keys in seen.items():
        if keys != expected:
            raise ValueError(f"{policy}: missing episodes {sorted(expected - keys)[:3]}")
    return rows


def _closed_loop(rows: list[Row]) -> dict[str, dict[int, Row]]:
    groups = defaultdict(list)
    for ep in rows:
        groups[ep["policy"], ep["family_id"]].append(ep)
    scores = defaultdict(dict)
    for (policy, fid), episodes in groups.items():
        scores[policy][fid] = {
            metric: sum(ep[col] for ep in episodes) / len(episodes)
            for metric, col in CL_FIELDS.items()
        }
    return scores


def _paired_rows(scores: dict[str, dict[int, Row]], resamples: int, seed: int) -> list[Row]:
    rows = []
    pairs = DEFAULT_PAIRS + tuple(("IS", ref) for ref in REFERENCES)
    for left, right in pairs:
        if left not in scores or right not in scores:
            continue
        for metric in (
            "D",
            "brier",
            "kl",
            "cl_net_utility",
            "update_err",
            "cl_success",
            "cl_wrong_help",
        ):
            if not all(metric in values for p in (left, right) for values in scores[p].values()):
                continue
            lhs, rhs = (
                {fid: values[metric] for fid, values in scores[p].items()} for p in (left, right)
            )
            result = paired_family_bootstrap(lhs, rhs, n_resamples=resamples, seed=seed)
            rows.append({"comparison": f"{left} - {right}", "metric": metric, **result})
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="For OOD use run_infer.py to write preds_<policy>_<split>.jsonl in --run-dir. "
        "OOD scoring uses only these predictions and writes to --out-dir/<split>/.",
    )
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--split", default="test", choices=["val", "test", *OOD_SPLITS])
    parser.add_argument("--backend", choices=["mock", "hf"], help="Label standalone predictions.")
    parser.add_argument(
        "--paper",
        action="store_true",
        help="Export LaTeX tables and vector PDFs in paper/ (requires matplotlib).",
    )
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--resamples", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=17)
    args = parser.parse_args()
    if args.resamples <= 0:
        parser.error("--resamples must be positive")

    run, out, split = args.run_dir, args.out_dir, args.split
    ood = split in OOD_SPLITS
    if ood:
        out = out / split
    # run_night writes unqualified plan and episodes files for val/test only. In particular,
    # test and ood_rewrite share IDs, so a key check alone would admit the wrong episodes.
    plan_path = run / "plan.json"
    plan = None
    if not ood and plan_path.exists():
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        if args.backend and plan.get("backend", args.backend) != args.backend:
            parser.error("--backend conflicts with plan.json")
    backend = (plan or {}).get("backend", args.backend)
    manifest_path = args.data_dir / "manifest.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    )
    samples = _evaluation_samples(args.data_dir, split, manifest)
    keys = {(s["family_id"], s["true_state"]) for s in samples.values()}
    episodes = [] if ood else _load_episodes_csv(run / "episodes.csv", keys)
    closed = _closed_loop(episodes)
    files = {p: run / f"preds_{p}_{split}.jsonl" for p in MODELS}
    models = [p for p in MODELS if files[p].exists()]

    # Standalone inference has no plan. A run_night directory must match its declared plan.
    if plan is not None:
        if plan["split"] != split:
            raise ValueError(f"plan.json split {plan['split']} does not match {split}")
        expected = {"direct", "multi", *plan["groups"]}
        if expected != set(models):
            raise ValueError(f"Predictions differ from plan.json: {sorted(expected ^ set(models))}")
        policies = expected.union(REFERENCES)
        if policies != closed.keys():
            raise ValueError(f"Episodes differ from plan.json: {sorted(policies ^ closed.keys())}")
    if not models and not closed:
        raise ValueError(f"No {split} predictions or episodes in {run}")

    focus = next((p for p in ("IS", "multi", *models) if p in models), None)
    summary, state_rows, updates = [], [], []
    scores = {}
    for policy in dict.fromkeys([*models, *REFERENCES, *closed]):
        if policy not in models and policy not in closed:
            continue
        family = {}
        row = {"policy": policy, "n_families": float(len(closed.get(policy, {})))}
        if policy in models:
            preds = _predictions(files[policy], samples)
            family, overall, pairs = compute_family_inference_metrics(list(samples.values()), preds)
            row.update(overall)
            state_rows.extend(summarize_updates(policy, pairs))
            if policy == focus:
                updates = pairs
        if policy in closed:
            cl = closed[policy]
            for fid, metrics in cl.items():
                family.setdefault(fid, {}).update(metrics)
            for metric in CL_FIELDS:
                row[metric] = sum(cl[f][metric] for f in sorted(cl)) / len(cl)
        scores[policy] = family
        summary.append(row)

    paired = _paired_rows(scores, args.resamples, args.seed)
    failures = [dict(ep, reason=failure_reason(ep)) for ep in episodes if not ep["success"]]
    out.mkdir(parents=True, exist_ok=True)
    columns = tuple(dict.fromkeys(k for row in summary for k in row))
    _write_csv(out / "summary.csv", summary, columns)
    _write_csv(out / "paired.csv", paired)
    _write_csv(out / "by_state.csv", state_rows)
    _write_csv(out / "failures.csv", failures, (*episodes[0], "reason") if episodes else ())
    _write_csv(
        out / "updates.csv",
        [
            {
                k: round(v, 6) if isinstance(v, float) else v
                for k, v in u.items()
                if k not in ("step2_text", "step3_text")
            }
            for u in updates
        ],
    )
    report_path = build_offline_html_report(
        summary_rows=summary,
        paired_rows=paired,
        updates_rows=updates,
        episodes_rows=episodes,
        state_rows=state_rows,
        focus_policy=focus,
        split=split,
        backend=backend,
        resamples=args.resamples,
        seed=args.seed,
        out_html=out / "report.html",
    )
    if args.paper or ood:
        # Keep evaluation provenance separate from the training records of individual groups.
        record_path = save_run_record(
            out / "evaluation",
            exp_id=f"{run.name}_{split}",
            group="eval",
            seed=args.seed,
            data_version=manifest.get("data_version", "unknown"),
            config_path="manifest.json",
            metrics={"policies": len(summary), "prefixes": len(samples), "episodes": len(episodes)},
            extra={
                "split": split,
                "backend": backend,
                "resamples": args.resamples,
                "models": models,
                "run_seed": (plan or {}).get("seed"),
            },
            repo_dir=Path(__file__).resolve().parents[1],
        )
        if args.paper:
            record = json.loads(record_path.read_text(encoding="utf-8"))
            export_paper(out / "paper", summary, paired, state_rows, record)
    print(
        json.dumps(
            {
                "summary_rows": len(summary),
                "paired_rows": len(paired),
                "failures": len(failures),
                "report": str(report_path),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
