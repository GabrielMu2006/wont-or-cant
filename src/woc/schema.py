"""Shared data schema validators and option-order helpers (see SPEC.md)."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

CANONICAL_STATES: tuple[str, ...] = ("AL", "AH", "BL", "BH")
VALID_SPLITS: frozenset[str] = frozenset(
    {"pilot", "train", "val", "test", "ood_terrain", "ood_rewrite"}
)
VALID_CONDITIONS: frozenset[str] = frozenset({"IS", "RS", "IH", "RH", "MS", "eval"})
VALID_CART_TIMINGS: frozenset[str] = frozenset({"none", "start", "delayed"})
VALID_STEPS: frozenset[int] = frozenset({1, 2, 3})


def _validate_probability_vector(probs: Sequence[float], name: str, tol: float = 1e-5) -> None:
    if not isinstance(probs, Sequence) or isinstance(probs, (str, bytes)):
        raise ValueError(f"{name} must be a sequence of 4 floats.")
    if len(probs) != len(CANONICAL_STATES):
        raise ValueError(f"{name} must have length 4, got {len(probs)}.")
    for idx, val in enumerate(probs):
        if not isinstance(val, (int, float)) or math.isnan(val) or math.isinf(val):
            raise ValueError(f"{name}[{idx}] is not a finite number: {val!r}")
        if val < -tol:
            raise ValueError(f"{name}[{idx}] must be >= 0, got {val}")
    total = sum(float(v) for v in probs)
    if abs(total - 1.0) > tol:
        raise ValueError(f"{name} must sum to 1.0 (tol={tol}), got {total}")


def validate_option_order(option_order: Sequence[str]) -> None:
    if len(option_order) != len(CANONICAL_STATES) or set(option_order) != set(CANONICAL_STATES):
        raise ValueError(
            f"option_order must be a permutation of {CANONICAL_STATES}, got {option_order!r}"
        )


def unshuffle_probs(
    option_values: Sequence[float],
    option_order: Sequence[str],
) -> list[float]:
    """Restore values aligned with `option_order` back to canonical order (AL, AH, BL, BH).

    Works for both raw option logits and normalized option probabilities.
    """
    validate_option_order(option_order)
    if len(option_values) != len(CANONICAL_STATES):
        raise ValueError(f"Expected 4 option values, got {len(option_values)}")
    mapping = {state: float(val) for state, val in zip(option_order, option_values)}
    return [mapping[state] for state in CANONICAL_STATES]


def validate_prefix_sample(sample: Mapping[str, Any]) -> None:
    """Validate a dataset prefix JSONL row against SPEC.md."""
    required = {
        "sample_id",
        "family_id",
        "split",
        "condition",
        "cart_timing",
        "step",
        "true_state",
        "option_order",
        "text",
        "q_ref",
    }
    missing = required - set(sample.keys())
    if missing:
        raise ValueError(f"Prefix sample missing required fields: {sorted(missing)}")

    if not isinstance(sample["sample_id"], str) or not sample["sample_id"].strip():
        raise ValueError("sample_id must be a non-empty string.")
    if not isinstance(sample["family_id"], int) or sample["family_id"] < 0:
        raise ValueError(f"family_id must be a non-negative int, got {sample['family_id']!r}")
    if sample["split"] not in VALID_SPLITS:
        raise ValueError(f"Invalid split: {sample['split']!r}")
    if sample["condition"] not in VALID_CONDITIONS:
        raise ValueError(f"Invalid condition: {sample['condition']!r}")
    if sample["cart_timing"] not in VALID_CART_TIMINGS:
        raise ValueError(f"Invalid cart_timing: {sample['cart_timing']!r}")
    if sample["step"] not in VALID_STEPS:
        raise ValueError(f"Invalid step: {sample['step']!r}")
    if sample["true_state"] not in CANONICAL_STATES:
        raise ValueError(f"Invalid true_state: {sample['true_state']!r}")
    if not isinstance(sample["text"], str) or not sample["text"].strip():
        raise ValueError("text must be a non-empty string.")

    validate_option_order(sample["option_order"])
    _validate_probability_vector(sample["q_ref"], name="q_ref")


def validate_prediction_record(record: Mapping[str, Any]) -> None:
    """Validate a model prediction JSONL row against SPEC.md."""
    required = {"sample_id", "family_id", "cart_timing", "step", "probs"}
    missing = required - set(record.keys())
    if missing:
        raise ValueError(f"Prediction record missing required fields: {sorted(missing)}")

    if not isinstance(record["sample_id"], str) or not record["sample_id"].strip():
        raise ValueError("sample_id must be a non-empty string.")
    if not isinstance(record["family_id"], int) or record["family_id"] < 0:
        raise ValueError(f"family_id must be a non-negative int, got {record['family_id']!r}")
    if record["cart_timing"] not in VALID_CART_TIMINGS:
        raise ValueError(f"Invalid cart_timing: {record['cart_timing']!r}")
    if record["step"] not in VALID_STEPS:
        raise ValueError(f"Invalid step: {record['step']!r}")

    _validate_probability_vector(record["probs"], name="probs")
