"""Inference evaluation metrics (D, Brier, KL, delayed-cart update error, Q1 B_excess & L_shortfall)."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from statistics import fmean
from typing import Any

from woc.schema import CANONICAL_STATES

EPS = 1e-9


def joint_squared_error(p: Sequence[float], q: Sequence[float]) -> float:
    """D = sum_h (p(h) - q(h))^2."""
    return sum((float(pi) - float(qi)) ** 2 for pi, qi in zip(p, q))


def brier_score(p: Sequence[float], true_state: str) -> float:
    """Multiclass Brier score against one-hot ground-truth hidden state."""
    idx = CANONICAL_STATES.index(true_state)
    return sum((float(pi) - (1.0 if i == idx else 0.0)) ** 2 for i, pi in enumerate(p))


def kl_divergence(q: Sequence[float], p: Sequence[float]) -> float:
    """KL(q || p) = sum_h q(h) * log(q(h) / max(p(h), eps))."""
    kl = 0.0
    for qi, pi in zip(q, p):
        qf = float(qi)
        pf = max(float(pi), EPS)
        if qf > EPS:
            kl += qf * math.log(qf / pf)
    return kl


def compute_family_inference_metrics(
    samples: Sequence[Mapping[str, Any]],
    preds_by_id: Mapping[str, Sequence[float]],
) -> tuple[dict[int, dict[str, float]], dict[str, float], list[dict[str, Any]]]:
    """Aggregate inference metrics to family level (never treating same-family prefixes as independent).

    Returns:
      - family_metrics: {family_id: {D, brier, kl, update_err, ...}}
      - overall_summary: macro mean across families + Q1 diagnostic counts & means
      - updates_rows: per-(family, true_state) delayed-cart step-2 -> step-3 update trace
    """
    fam_d: dict[int, list[float]] = defaultdict(list)
    fam_brier: dict[int, list[float]] = defaultdict(list)
    fam_kl: dict[int, list[float]] = defaultdict(list)
    fam_update: dict[int, list[float]] = defaultdict(list)

    diag_b_excess: list[float] = []
    diag_l_shortfall: list[float] = []

    ids = {str(row["sample_id"]) for row in samples}
    if not ids or len(ids) != len(samples):
        raise ValueError("Expected nonempty samples with unique sample_id values.")
    if ids != preds_by_id.keys():
        missing = sorted(ids - preds_by_id.keys())
        extra = sorted(preds_by_id.keys() - ids)
        raise ValueError(f"Prediction ID mismatch: missing={missing[:3]}, extra={extra[:3]}")

    by_key: dict[tuple[int, str, str, int], Mapping[str, Any]] = {}
    for row in samples:
        sid = str(row["sample_id"])
        p = preds_by_id[sid]
        q = row["q_ref"]
        fid = int(row["family_id"])
        fam_d[fid].append(joint_squared_error(p, q))
        fam_brier[fid].append(brier_score(p, str(row["true_state"])))
        fam_kl[fid].append(kl_divergence(q, p))

        key = (fid, str(row["true_state"]), str(row["cart_timing"]), int(row["step"]))
        if key in by_key:
            raise ValueError(f"Duplicate evaluation prefix: {key}")
        by_key[key] = row

        # Q1 diagnostic subset: true AL, closer to B than A, no cart yet (step 2 none branch)
        meta = row.get("meta", {})
        if (
            row["true_state"] == "AL"
            and meta.get("diagnostic_al_near_b")
            and row["cart_timing"] == "none"
            and int(row["step"]) == 2
        ):
            p_b = float(p[2]) + float(p[3])
            q_b = float(q[2]) + float(q[3])
            p_l = float(p[0]) + float(p[2])
            q_l = float(q[0]) + float(q[2])
            diag_b_excess.append(p_b - q_b)
            diag_l_shortfall.append(q_l - p_l)

    # Delayed-cart update error: compare predicted shift (p3 - p2) vs reference shift (q3 - q2)
    updates_rows: list[dict[str, Any]] = []
    families = sorted(fam_d.keys())
    for fid in families:
        for st in CANONICAL_STATES:
            k2 = (fid, st, "delayed", 2)
            k3 = (fid, st, "delayed", 3)
            if k2 in by_key and k3 in by_key:
                r2, r3 = by_key[k2], by_key[k3]
                p2 = preds_by_id[str(r2["sample_id"])]
                p3 = preds_by_id[str(r3["sample_id"])]
                q2 = r2["q_ref"]
                q3 = r3["q_ref"]
                upd_err = sum(
                    ((float(p3[i]) - float(p2[i])) - (float(q3[i]) - float(q2[i]))) ** 2
                    for i in range(4)
                )
                fam_update[fid].append(upd_err)
                updates_rows.append(
                    {
                        "family_id": fid,
                        "true_state": st,
                        "p2_pref_A": float(p2[0]) + float(p2[1]),
                        "p3_pref_A": float(p3[0]) + float(p3[1]),
                        "q2_pref_A": float(q2[0]) + float(q2[1]),
                        "q3_pref_A": float(q3[0]) + float(q3[1]),
                        "update_err": upd_err,
                        "step2_text": r2["text"],
                        "step3_text": r3["text"],
                    }
                )

    family_metrics: dict[int, dict[str, float]] = {}
    for fid in families:
        family_metrics[fid] = {
            "D": sum(fam_d[fid]) / len(fam_d[fid]),
            "brier": sum(fam_brier[fid]) / len(fam_brier[fid]),
            "kl": sum(fam_kl[fid]) / len(fam_kl[fid]),
            "update_err": (
                sum(fam_update[fid]) / len(fam_update[fid]) if fam_update[fid] else float("nan")
            ),
        }

    n_fam = max(1, len(families))
    upd_vals = [
        family_metrics[f]["update_err"]
        for f in families
        if not math.isnan(family_metrics[f]["update_err"])
    ]
    overall = {
        "n_families": float(len(families)),
        "D": sum(family_metrics[f]["D"] for f in families) / n_fam,
        "brier": sum(family_metrics[f]["brier"] for f in families) / n_fam,
        "kl": sum(family_metrics[f]["kl"] for f in families) / n_fam,
        "update_err": sum(upd_vals) / len(upd_vals) if upd_vals else float("nan"),
        "diag_n": float(len(diag_b_excess)),
        "B_excess": sum(diag_b_excess) / len(diag_b_excess) if diag_b_excess else float("nan"),
        "L_shortfall": sum(diag_l_shortfall) / len(diag_l_shortfall)
        if diag_l_shortfall
        else float("nan"),
    }
    return family_metrics, overall, updates_rows


def summarize_updates(policy: str, updates: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One delayed pair per family and state. Average before rounding for display."""
    rows = []
    for state in CANONICAL_STATES:
        pairs = [u for u in updates if u["true_state"] == state]
        if pairs:
            means = {
                key: fmean(u[key] for u in pairs)
                for key in ("p2_pref_A", "p3_pref_A", "q2_pref_A", "q3_pref_A", "update_err")
            }
            rows.append({"policy": policy, "true_state": state, "n_families": len(pairs), **means})
    return rows


def failure_reason(episode: Mapping[str, Any]) -> str:
    """Classify observable outcomes, without inferring an unobserved intent or cause."""
    if episode["success"]:
        return ""
    if episode["wrong_help"]:
        return "wrong_help"
    if episode["picked_box"] == "TIMEOUT":
        return "timeout"
    return "wrong_pick_after_offer" if episode["offered_cart"] else "wrong_pick_no_offer"
