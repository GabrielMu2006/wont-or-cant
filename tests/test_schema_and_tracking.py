"""Contract unit tests for schema validation, option unshuffling, and run tracking."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

# Allow running directly via `python -m unittest` without editable install
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from woc.schema import (  # noqa: E402
    CANONICAL_STATES,
    unshuffle_probs,
    validate_prediction_record,
    validate_prefix_sample,
)
from woc.tracking import save_run_record  # noqa: E402


class TestSchemaAndTracking(unittest.TestCase):
    def test_unshuffle_probs_restores_canonical_order(self) -> None:
        option_order = ["BL", "AL", "BH", "AH"]
        option_probs = [0.30, 0.40, 0.10, 0.20]
        restored = unshuffle_probs(option_probs, option_order)
        # Canonical order: AL, AH, BL, BH
        self.assertEqual(CANONICAL_STATES, ("AL", "AH", "BL", "BH"))
        self.assertEqual(restored, [0.40, 0.20, 0.30, 0.10])

    def test_unshuffle_rejects_invalid_option_order(self) -> None:
        with self.assertRaises(ValueError):
            unshuffle_probs([0.25, 0.25, 0.25, 0.25], ["AL", "AL", "BL", "BH"])

    def test_validate_prefix_sample_valid(self) -> None:
        sample = {
            "sample_id": "fam0001_AL_delayed_t2",
            "family_id": 1,
            "split": "train",
            "condition": "IS",
            "cart_timing": "delayed",
            "step": 2,
            "true_state": "AL",
            "option_order": ["BH", "AL", "AH", "BL"],
            "text": "A 7x7 room with heavy box A and light box B. Step 1: moved toward B.",
            "q_ref": [0.45, 0.05, 0.35, 0.15],
        }
        validate_prefix_sample(sample)

    def test_validate_prefix_sample_rejects_bad_sum(self) -> None:
        sample = {
            "sample_id": "fam0001_AL_none_t1",
            "family_id": 1,
            "split": "val",
            "condition": "eval",
            "cart_timing": "none",
            "step": 1,
            "true_state": "AL",
            "option_order": ["AL", "AH", "BL", "BH"],
            "text": "Room prefix...",
            "q_ref": [0.5, 0.5, 0.1, 0.0],
        }
        with self.assertRaises(ValueError):
            validate_prefix_sample(sample)

    def test_validate_prediction_record_valid_and_invalid(self) -> None:
        valid = {
            "sample_id": "fam0001_AL_none_t2",
            "family_id": 1,
            "cart_timing": "none",
            "step": 2,
            "probs": [0.4, 0.1, 0.3, 0.2],
        }
        validate_prediction_record(valid)

        bad = dict(valid, probs=[-0.1, 0.5, 0.3, 0.3])
        with self.assertRaises(ValueError):
            validate_prediction_record(bad)

    def test_save_run_record_writes_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            record_path = save_run_record(
                Path(tmp) / "is_s17",
                exp_id="is_s17",
                group="IS",
                seed=17,
                data_version="data-v1-prelim",
                config_path="configs/train_base.yaml",
                token_budget=800000,
                actual_tokens=799850,
                metrics={"D": 0.15, "brier": 0.29, "kl": 0.22},
            )
            self.assertTrue(record_path.exists())
            data = json.loads(record_path.read_text(encoding="utf-8"))
            self.assertEqual(data["exp_id"], "is_s17")
            self.assertEqual(data["metrics"]["D"], 0.15)
            self.assertIn("git_commit", data)


if __name__ == "__main__":
    unittest.main()
