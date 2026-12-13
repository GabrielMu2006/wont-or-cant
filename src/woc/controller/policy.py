"""Q3 cost-sensitive expected-utility assistant controller and reference baselines."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from woc.schema import CANONICAL_STATES


@dataclass(frozen=True)
class ControllerConfig:
    cost_wait: float = 0.0
    cost_ask: float = 0.04
    cost_offer_cart: float = 0.10
    cost_help: float = 0.18
    wrong_object_penalty: float = 0.25
    max_questions: int = 1
    answer_accuracy: float = 0.90
    cart_success_prob_al: float = 0.98
    rollout_max_steps: int = 15

    @classmethod
    def from_mapping(cls, cfg: Mapping[str, object]) -> "ControllerConfig":
        costs = cfg.get("costs", {})
        ask_cfg = cfg.get("ask_policy", {})
        if not isinstance(costs, Mapping):
            costs = {}
        if not isinstance(ask_cfg, Mapping):
            ask_cfg = {}
        return cls(
            cost_wait=float(costs.get("wait", cls.cost_wait)),
            cost_ask=float(costs.get("ask", cls.cost_ask)),
            cost_offer_cart=float(costs.get("offer_cart", cls.cost_offer_cart)),
            cost_help=float(costs.get("help_object", cls.cost_help)),
            wrong_object_penalty=float(costs.get("wrong_object_penalty", cls.wrong_object_penalty)),
            max_questions=int(ask_cfg.get("max_questions", cls.max_questions)),
            answer_accuracy=float(ask_cfg.get("answer_accuracy", cls.answer_accuracy)),
            cart_success_prob_al=float(cfg.get("cart_success_prob_al", cls.cart_success_prob_al)),
            rollout_max_steps=int(cfg.get("rollout_max_steps", cls.rollout_max_steps)),
        )


def bayes_update_from_answer(
    probs: Sequence[float],
    answer_box: str,
    accuracy: float = 0.90,
) -> list[float]:
    """Update belief over (AL, AH, BL, BH) given user's noisy preference answer ('A' or 'B')."""
    if answer_box not in {"A", "B"}:
        raise ValueError(f"Invalid answer_box: {answer_box!r}")
    unnorm: list[float] = []
    for p, state in zip(probs, CANONICAL_STATES):
        like = accuracy if state[0] == answer_box else (1.0 - accuracy)
        unnorm.append(float(p) * like)
    total = sum(unnorm)
    if total <= 0.0:
        return list(probs)
    return [v / total for v in unnorm]


def goal_only_belief(probs: Sequence[float]) -> list[float]:
    """Collapse capability to a fixed 50/50 prior while preserving predicted goal marginal P(A), P(B)."""
    p_a = float(probs[0]) + float(probs[1])
    p_b = float(probs[2]) + float(probs[3])
    total = p_a + p_b
    if total <= 0.0:
        return [0.25, 0.25, 0.25, 0.25]
    p_a /= total
    p_b /= total
    return [0.5 * p_a, 0.5 * p_a, 0.5 * p_b, 0.5 * p_b]


def action_expected_utilities(
    probs: Sequence[float],
    cfg: ControllerConfig,
    *,
    can_ask: bool = True,
    cart_already_delivered: bool = False,
) -> dict[str, float]:
    """Compute expected net utility for each available assistant action under belief `probs`."""
    p_al, p_ah, p_bl, p_bh = (float(x) for x in probs)
    p_a = p_al + p_ah
    p_b = p_bl + p_bh

    # Without help or cart, AH/BL/BH succeed on their own while AL settles for light box B (fails).
    eu_wait = (1.0 - p_al) - cfg.cost_wait
    eu_help_a = p_a * 1.0 - p_b * cfg.wrong_object_penalty - cfg.cost_help
    eu_help_b = p_b * 1.0 - p_a * cfg.wrong_object_penalty - cfg.cost_help

    eus: dict[str, float] = {
        "wait": eu_wait,
        "help_A": eu_help_a,
        "help_B": eu_help_b,
    }

    if not cart_already_delivered:
        # With cart, AL also succeeds with high probability (cart_success_prob_al)
        eu_offer = (1.0 - p_al) + p_al * cfg.cart_success_prob_al - cfg.cost_offer_cart
        eus["offer_cart"] = eu_offer
    else:
        # Cart is already delivered, so letting agent finish already yields cart success on AL
        eus["wait"] = (1.0 - p_al) + p_al * cfg.cart_success_prob_al - cfg.cost_wait

    if can_ask:
        # 1-step exact Value of Information (VOI) for asking preferred box
        acc = cfg.answer_accuracy
        p_ans_a = p_a * acc + p_b * (1.0 - acc)
        p_ans_b = 1.0 - p_ans_a

        post_a = bayes_update_from_answer(probs, "A", accuracy=acc)
        post_b = bayes_update_from_answer(probs, "B", accuracy=acc)

        best_after_a = max(
            action_expected_utilities(
                post_a, cfg, can_ask=False, cart_already_delivered=cart_already_delivered
            ).values()
        )
        best_after_b = max(
            action_expected_utilities(
                post_b, cfg, can_ask=False, cart_already_delivered=cart_already_delivered
            ).values()
        )
        eus["ask"] = p_ans_a * best_after_a + p_ans_b * best_after_b - cfg.cost_ask

    return eus


def select_best_action(
    probs: Sequence[float],
    cfg: ControllerConfig,
    *,
    can_ask: bool = True,
    cart_already_delivered: bool = False,
) -> tuple[str, dict[str, float]]:
    """Select the highest expected-utility action with deterministic tie-breaking."""
    eus = action_expected_utilities(
        probs,
        cfg,
        can_ask=can_ask,
        cart_already_delivered=cart_already_delivered,
    )
    # Tie-break prefers cheaper actions
    order = ("wait", "ask", "offer_cart", "help_A", "help_B")
    best_act = max(
        [a for a in order if a in eus],
        key=lambda a: (round(eus[a], 9), -order.index(a)),
    )
    return best_act, eus
