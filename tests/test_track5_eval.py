"""Evaluation checks on small, fully specified validation fixtures."""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from woc.eval.bootstrap import paired_family_bootstrap
from woc.eval.metrics import compute_family_inference_metrics
from woc.schema import CANONICAL_STATES


def test_macro_average_and_delayed_shift():
    # Family 1 has twice the weight of family 2 under an incorrect prefix average.
    samples = [
        {
            "sample_id": sid,
            "family_id": fid,
            "true_state": "AL",
            "cart_timing": "delayed",
            "step": step,
            "q_ref": q,
            "text": "event",
        }
        for sid, fid, step, q in [
            ("before", 1, 2, [0, 0, 1, 0]),
            ("after", 1, 3, [1, 0, 0, 0]),
            ("other", 2, 2, [1, 0, 0, 0]),
        ]
    ]
    preds = {"before": [0, 0, 1, 0], "after": [0, 0, 1, 0], "other": [1, 0, 0, 0]}
    families, summary, changes = compute_family_inference_metrics(samples, preds)
    assert families[1]["D"] == 1
    assert summary["D"] == 0.5
    assert summary["brier"] == 1
    assert summary["update_err"] == 2
    assert len(changes) == 1
    assert changes[0]["q3_pref_A"] - changes[0]["q2_pref_A"] == 1


def test_paired_resampling_respects_family_keys():
    left = {11: 1.25, 12: 2.25}
    right = {12: 2.0, 11: 1.0}
    result = paired_family_bootstrap(left, right, n_resamples=50)
    assert result["ci95_low"] == result["ci95_high"] == 0.25
    assert not result["crosses_zero"]


@pytest.fixture
def inputs(tmp_path):
    samples, predictions = [], []
    for state in CANONICAL_STATES:
        for timing in ("none", "start", "delayed"):
            for step in (1, 2, 3):
                key = {
                    "sample_id": f"{state}_{timing}_{step}",
                    "family_id": 11,
                    "cart_timing": timing,
                    "step": step,
                }
                samples.append(
                    dict(
                        **key,
                        split="val",
                        condition="eval",
                        true_state=state,
                        option_order=CANONICAL_STATES,
                        q_ref=[0.25] * 4,
                        text="Observed <movement> & actions.",
                    )
                )
                predictions.append(dict(**key, probs=[0.25] * 4))
    write_jsonl(tmp_path / "val_eval.jsonl", samples)
    return predictions


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def run_score(tmp_path):
    root = Path(__file__).resolve().parents[1]
    return subprocess.run(
        [
            sys.executable,
            "scripts/score.py",
            "--data-dir",
            str(tmp_path),
            "--run-dir",
            str(tmp_path),
            "--split",
            "val",
            "--out-dir",
            str(tmp_path / "out"),
            "--resamples",
            "37",
        ],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )


def test_standalone_inference(tmp_path, inputs):
    write_jsonl(tmp_path / "preds_IS_val.jsonl", reversed(inputs))
    result = run_score(tmp_path)
    assert result.returncode == 0, result.stderr
    with (tmp_path / "out/summary.csv").open() as f:
        (row,) = csv.DictReader(f)
    page = (tmp_path / "out/report.html").read_text(encoding="utf-8")
    assert "Observed &lt;movement&gt; &amp; actions." in page
    assert float(row["D"]) == 0
    assert float(row["brier"]) == 0.75
    assert float(row["update_err"]) == 0


@pytest.mark.parametrize("right", [{11: 0.1}, {11: 0.1, 12: float("nan")}])
def test_invalid_pairs_do_not_silently_change_the_cohort(right):
    with pytest.raises(ValueError):
        paired_family_bootstrap({11: 0.1, 12: 0.2}, right, n_resamples=10)


@pytest.mark.parametrize(
    ("problem", "error"),
    [
        ("missing", "missing 1 predictions"),
        ("duplicate", "duplicate prediction"),
        ("unknown", "unknown sample"),
        ("mismatch", "mismatched step"),
        ("probability", "must sum to 1"),
        ("plan", "Predictions differ from plan.json"),
        ("split", "plan.json split"),
    ],
)
def test_invalid_predictions_are_rejected_before_writing(tmp_path, inputs, problem, error):
    if problem == "missing":
        inputs.pop()
    elif problem == "duplicate":
        inputs.append(inputs[0])
    elif problem == "unknown":
        inputs[0]["sample_id"] = "unrecognized"
    elif problem == "mismatch":
        inputs[0]["step"] = 2
    elif problem == "probability":
        inputs[0]["probs"] = [0] * 4
    else:
        plan = {"groups": ["IS"], "split": "other" if problem == "split" else "val"}
        (tmp_path / "plan.json").write_text(json.dumps(plan))
    write_jsonl(tmp_path / "preds_IS_val.jsonl", inputs)
    result = run_score(tmp_path)
    assert result.returncode and error in result.stderr
    assert not (tmp_path / "out/report.html").exists()


def write_episodes(tmp_path, problem=None):
    rows = [
        (
            "policy,family_id,true_state,first_action,final_decision,asked,offered_cart,"
            "helped_box,wrong_help,picked_box,success,cost,net_utility"
        ),
        "direct,11,AL,wait,wait->wait,0,0,,0,B,0,0,0",
        "direct,11,AH,ask,help_B,1,0,B,1,B,0,0.47,-0.47",
        "direct,11,BL,offer_cart,offer_cart->wait,0,1,,0,A,0,0.1,-0.1",
        "direct,11,BH,wait,wait->wait,1,0,,0,TIMEOUT,0,0.04,-0.04",
    ]
    rows.extend(f"IS,11,{s},wait,wait->wait,0,0,,0,{s[0]},1,0,1" for s in CANONICAL_STATES)
    if problem == "missing":
        rows.pop()
    elif problem == "duplicate":
        rows.append(rows[-1])
    elif problem == "utility":
        rows[-1] += "00"
    (tmp_path / "episodes.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")


@pytest.mark.parametrize("problem", ["missing", "duplicate", "utility"])
def test_invalid_episodes_are_rejected(tmp_path, inputs, problem):
    write_episodes(tmp_path, problem)
    result = run_score(tmp_path)
    assert result.returncode and ("episode" in result.stderr or "net_utility" in result.stderr)
    assert not (tmp_path / "out/summary.csv").exists()


def test_cross_policy_diagnostics_with_no_is_failures(tmp_path, inputs):
    write_episodes(tmp_path)
    for policy in ("IS", "direct"):
        write_jsonl(tmp_path / f"preds_{policy}_val.jsonl", inputs)
    result = run_score(tmp_path)
    assert result.returncode == 0, result.stderr
    out = tmp_path / "out"
    with (out / "failures.csv").open() as f:
        failures = list(csv.DictReader(f))
    assert len(failures) == 4
    assert {r["policy"] for r in failures} == {"direct"}
    assert {r["reason"] for r in failures} == {
        "wrong_help",
        "timeout",
        "wrong_pick_after_offer",
        "wrong_pick_no_offer",
    }
    with (out / "by_state.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 8
    with (out / "paired.csv").open() as f:
        pairs = {r["metric"]: r for r in csv.DictReader(f)}
    assert float(pairs["cl_success"]["diff_left_minus_right"]) == 1
    assert float(pairs["cl_wrong_help"]["diff_left_minus_right"]) == -0.25
    assert float(pairs["cl_net_utility"]["diff_left_minus_right"]) == pytest.approx(1.1525)
    page = (out / "report.html").read_text(encoding="utf-8")
    assert "37 resamples" in page and "4 failures in 8 episodes" in page
    assert "wait → ask → wait" in page and "ask → help_B" in page
    assert "Wrong pick without offer" in page and "Wrong box helped" in page


def test_no_failures_overwrites_previous_results(tmp_path, inputs):
    write_episodes(tmp_path)
    assert run_score(tmp_path).returncode == 0
    path = tmp_path / "episodes.csv"
    rows = path.read_text().splitlines()
    path.write_text("\n".join([rows[0], *rows[-4:]]) + "\n")
    result = run_score(tmp_path)
    assert result.returncode == 0, result.stderr
    with (tmp_path / "out/failures.csv").open() as f:
        reader = csv.DictReader(f)
        assert "reason" in reader.fieldnames and list(reader) == []
    page = (tmp_path / "out/report.html").read_text(encoding="utf-8")
    assert "0 failures in 4 episodes" in page


def test_manifest_detects_an_entire_missing_family(tmp_path, inputs):
    (tmp_path / "manifest.json").write_text(json.dumps({"families": {"val": 2}}))
    write_jsonl(tmp_path / "preds_IS_val.jsonl", inputs)
    result = run_score(tmp_path)
    assert result.returncode and "family count" in result.stderr
