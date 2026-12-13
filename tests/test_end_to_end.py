"""Comprehensive CPU end-to-end tests covering simulator, dataset, controller, mock inference, and eval."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from woc.controller.closed_loop import (  # noqa: E402
    evaluate_policy_closed_loop,
    index_samples,
    load_test_layouts,
)
from woc.controller.policy import ControllerConfig, select_best_action  # noqa: E402
from woc.eval.bootstrap import paired_family_bootstrap  # noqa: E402
from woc.eval.metrics import compute_family_inference_metrics  # noqa: E402
from woc.eval.report import build_offline_html_report  # noqa: E402
from woc.modeling.infer import load_jsonl, run_mock_inference  # noqa: E402
from woc.modeling.train import canonical_target_distribution, truncate_by_token_budget  # noqa: E402
from woc.sim.dataset import generate_dataset, rollout_family_branches  # noqa: E402
from woc.sim.planner import PlannerConfig  # noqa: E402
from woc.sim.posterior import compute_exact_posterior_trajectory  # noqa: E402
from woc.sim.world import Layout, canonical_layout_signature  # noqa: E402


class TestEndToEndBaseline(unittest.TestCase):
    def test_symmetry_signature_deduplicates_rotation_mirror_and_box_swap(self) -> None:
        base = Layout(0, 7, 7, (1, 1), (5, 1), (1, 5), (3, 3))
        swapped = Layout(1, 7, 7, (1, 1), (1, 5), (5, 1), (3, 3))
        mirrored = Layout(2, 7, 7, (5, 1), (1, 1), (5, 5), (3, 3))
        self.assertEqual(canonical_layout_signature(base), canonical_layout_signature(swapped))
        self.assertEqual(canonical_layout_signature(base), canonical_layout_signature(mirrored))

    def test_none_and_delayed_branches_share_exact_steps_1_and_2(self) -> None:
        lay = Layout(0, 7, 7, (2, 2), (5, 2), (2, 5), (0, 0))
        cfg = PlannerConfig()
        branches = rollout_family_branches(lay, "AL", cfg, base_seed=17, max_steps=3)
        for idx in (0, 1):
            self.assertEqual(branches["none"][idx].action, branches["delayed"][idx].action)
            self.assertEqual(branches["none"][idx].state_after, branches["delayed"][idx].state_after)
        self.assertTrue(branches["delayed"][2].cart_delivered_before_step)
        self.assertFalse(branches["none"][2].cart_delivered_before_step)

    def test_exact_posterior_sums_to_one_and_uses_no_future_leakage(self) -> None:
        lay = Layout(0, 7, 7, (2, 2), (5, 2), (2, 5), (0, 0))
        cfg = PlannerConfig()
        branches = rollout_family_branches(lay, "AL", cfg, base_seed=17, max_steps=3)
        q_none = compute_exact_posterior_trajectory(
            lay,
            [e.state_before for e in branches["none"]],
            [e.action for e in branches["none"]],
            cfg,
        )
        q_del = compute_exact_posterior_trajectory(
            lay,
            [e.state_before for e in branches["delayed"]],
            [e.action for e in branches["delayed"]],
            cfg,
        )
        # Posteriors at steps 1 and 2 must be identical between none and delayed branches
        self.assertEqual(q_none[0], q_del[0])
        self.assertEqual(q_none[1], q_del[1])
        for q in q_del:
            self.assertAlmostEqual(sum(q), 1.0, places=6)

    def test_controller_prefers_offer_cart_for_high_al_and_wait_for_ah(self) -> None:
        ctrl = ControllerConfig()
        act_al, _ = select_best_action([0.90, 0.03, 0.04, 0.03], ctrl)
        act_ah, _ = select_best_action([0.02, 0.94, 0.02, 0.02], ctrl)
        act_unc, _ = select_best_action([0.25, 0.00, 0.40, 0.35], ctrl)
        self.assertEqual(act_al, "offer_cart")
        self.assertEqual(act_ah, "wait")
        self.assertEqual(act_unc, "ask")

    def test_token_budget_truncation_and_targets(self) -> None:
        rows = [
            {"true_state": "AL", "q_ref": [0.7, 0.1, 0.1, 0.1]},
            {"true_state": "BH", "q_ref": [0.1, 0.1, 0.1, 0.7]},
            {"true_state": "AH", "q_ref": [0.1, 0.7, 0.1, 0.1]},
        ]
        sel, used = truncate_by_token_budget(rows, [100, 120, 150], token_budget=250)
        self.assertEqual(len(sel), 2)
        self.assertEqual(used, 220)
        self.assertEqual(canonical_target_distribution(rows[0], "IS"), [0.7, 0.1, 0.1, 0.1])
        self.assertEqual(canonical_target_distribution(rows[1], "IH"), [0.0, 0.0, 0.0, 1.0])

    def test_mini_end_to_end_pipeline(self) -> None:
        mini_cfg = {
            "data_version": "data-mini-test",
            "seed": 17,
            "splits": {
                "pilot_families": 4,
                "train_families": 6,
                "val_families": 4,
                "test_families": 6,
            },
            "grid": {"width": 7, "height": 7, "steps_to_extract": [1, 2, 3]},
            "planner": {
                "beta": 4.0,
                "move_cost": 0.45,
                "bare_lift_cost_low": 9.0,
                "bare_lift_cost_high": 1.0,
                "cart_lift_cost": 0.8,
                "light_lift_cost": 0.4,
                "pick_cart_cost": 0.2,
                "preferred_reward": 8.0,
                "other_reward": 3.0,
            },
            "random_condition_probs": {"none": 0.75, "start": 0.125, "delayed": 0.125},
            "matched_pool_multiplier": 3,
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = generate_dataset(mini_cfg, output_root=root / "data")
            self.assertEqual(manifest["families"]["test"], 6)
            self.assertEqual(manifest["counts"]["train_IS"], 6 * 4 * 3 * 3)

            data_dir = root / "data" / "data-mini-test"
            test_samples = load_jsonl(data_dir / "test_eval.jsonl")

            # Verify no hidden state string leaks into rendered prompt text
            for row in test_samples:
                self.assertNotIn(f"true_state", row["text"])
                if row["cart_timing"] == "delayed" and row["step"] < 3:
                    self.assertNotIn("Assistant delivers a cart", row["text"])

            # Verify none and delayed step-2 texts are identical for same (family, state)
            by_key = {(r["family_id"], r["true_state"], r["cart_timing"], r["step"]): r for r in test_samples}
            for fid in range(14, 20):
                self.assertEqual(
                    by_key[(fid, "AL", "none", 2)]["text"],
                    by_key[(fid, "AL", "delayed", 2)]["text"],
                )

            preds_direct = run_mock_inference(test_samples, profile="direct", seed=17)
            preds_is = run_mock_inference(test_samples, profile="IS", seed=17)

            fam_d, sum_d, _ = compute_family_inference_metrics(
                test_samples, {r["sample_id"]: r["probs"] for r in preds_direct}
            )
            fam_is, sum_is, upd_is = compute_family_inference_metrics(
                test_samples, {r["sample_id"]: r["probs"] for r in preds_is}
            )
            self.assertLess(sum_is["D"], sum_d["D"])

            boot = paired_family_bootstrap(
                {f: m["D"] for f, m in fam_is.items()},
                {f: m["D"] for f, m in fam_d.items()},
                n_resamples=200,
                seed=17,
            )
            self.assertLess(boot["diff_left_minus_right"], 0.0)

            layouts = load_test_layouts(data_dir, split="test")
            samples_idx = index_samples(data_dir / "test_eval.jsonl")
            eps_oracle, summ_oracle = evaluate_policy_closed_loop(
                policy_name="oracle_ref",
                test_layouts=layouts,
                test_samples_by_key=samples_idx,
                preds_by_key=None,
                planner_cfg=PlannerConfig.from_mapping(mini_cfg["planner"]),
                ctrl_cfg=ControllerConfig(),
                sim_seed=17,
                mode="oracle_ref",
            )
            self.assertEqual(len(eps_oracle), 6 * 4)
            self.assertGreater(summ_oracle["net_utility"], 0.85)

            html_path = build_offline_html_report(
                summary_rows=[{"policy": "IS", **sum_is}, {"policy": "direct", **sum_d}],
                paired_rows=[{"comparison": "IS - direct", "metric": "D", **boot}],
                updates_rows=upd_is,
                episodes_rows=eps_oracle,
                out_html=root / "report.html",
            )
            self.assertTrue(html_path.exists())
            self.assertIn("Interactive Delayed-Cart", html_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
