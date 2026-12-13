"""Regression checks for zero-shot wording and the four numbered options."""
from itertools import permutations
import unittest

from woc.modeling.prompts import ANSWER_CUE, MULTI_ANSWER_CUE, OPTION_TOKENS, format_prompt
from woc.schema import CANONICAL_STATES, unshuffle_probs
from woc.sim.renderer import STATE_DESCRIPTIONS_STANDARD, render_prefix_text
from woc.sim.world import Layout


class Track2Tests(unittest.TestCase):
    def test_multi_describes_effort_without_asserting_impossibility(self):
        prompt = format_prompt("Observed events:\n", "multi").lower()
        self.assertIn("effort", prompt)
        self.assertNotIn("inability to lift", prompt)
        self.assertNotIn("cannot lift", prompt)

    def test_zero_shot_control_and_training_stay_separate(self):
        observation = "Step 1: Agent moves right from (1, 3) to (2, 3)."
        direct = format_prompt(observation, "direct")
        train = format_prompt(observation, "train")
        self.assertIn("single most likely explanation", direct)
        self.assertNotIn("cart", direct.lower())
        self.assertNotIn("cart", train.lower())
        self.assertEqual(format_prompt(observation), train)
        self.assertNotEqual(format_prompt(observation, "multi"), direct)

    def test_multi_uses_only_observed_evidence(self):
        body = "Observed events:\nStep 1: Agent moves right."
        multi = format_prompt(body, "multi")
        self.assertIn("Compare all four explanations", MULTI_ANSWER_CUE)
        self.assertIn("observed events so far", MULTI_ANSWER_CUE)
        self.assertIn("travel distance", MULTI_ANSWER_CUE)
        self.assertNotIn("1, 2, 3, or 4", multi)
        self.assertNotIn(MULTI_ANSWER_CUE, format_prompt(body, "direct"))
        self.assertNotIn(MULTI_ANSWER_CUE, format_prompt(body, "train"))

    def test_scene_option_order_and_answer_cue(self):
        scene = Layout(0, 7, 7, (1, 3), (6, 2), (0, 6), (4, 4))
        self.assertEqual(OPTION_TOKENS, ("1", "2", "3", "4"))
        self.assertEqual(ANSWER_CUE, "\nAnswer (1, 2, 3, or 4): ")
        canonical = [0.1, 0.2, 0.3, 0.4]
        for order in permutations(CANONICAL_STATES):
            body = render_prefix_text(scene, [], order, cart_at_start=False)
            choices = [f"{i}. {STATE_DESCRIPTIONS_STANDARD[h]}" for i, h in enumerate(order, 1)]
            self.assertEqual(body.splitlines()[-4:], choices)
            for mode in ("direct", "multi", "train"):
                prompt = format_prompt(body, mode)
                cue = MULTI_ANSWER_CUE if mode == "multi" else ANSWER_CUE
                self.assertTrue(prompt.endswith(body + cue))
                self.assertEqual(prompt.count(body), 1)
            scores = [canonical[CANONICAL_STATES.index(h)] for h in order]
            self.assertEqual(unshuffle_probs(scores, order), canonical)


if __name__ == "__main__":
    unittest.main()
