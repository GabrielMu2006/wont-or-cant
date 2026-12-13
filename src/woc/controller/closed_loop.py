"""Closed-loop 480-episode evaluator reusing precomputed step-2/step-3 model predictions."""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path
from typing import Any, Mapping, Sequence

from woc.controller.policy import (
    ControllerConfig,
    bayes_update_from_answer,
    goal_only_belief,
    select_best_action,
)
from woc.schema import CANONICAL_STATES
from woc.sim.dataset import rollout_family_branches
from woc.sim.planner import PlannerConfig, sample_action
from woc.sim.world import (
    Layout,
    WorldState,
    apply_action,
    choose_delayed_cart_pos,
    compute_distance_matrix,
    deliver_cart,
)


def _rollout_to_pickup(
    layout: Layout,
    start_state: WorldState,
    true_state: str,
    planner_cfg: PlannerConfig,
    rng: random.Random,
    max_extra_steps: int,
    dist_map: dict,
) -> str | None:
    """Continue simulating the agent until a box is picked up or timeout."""
    cur = start_state
    for _ in range(max_extra_steps):
        if cur.picked_box is not None:
            return cur.picked_box
        act, _ = sample_action(layout, cur, true_state, planner_cfg, rng, dist_map=dist_map)
        cur = apply_action(layout, cur, act)
    return cur.picked_box


def _simulate_answer(
    true_state: str,
    accuracy: float,
    rng: random.Random,
) -> str:
    preferred = true_state[0]
    other = "B" if preferred == "A" else "A"
    return preferred if rng.random() < accuracy else other


def evaluate_policy_closed_loop(
    *,
    policy_name: str,
    test_layouts: Sequence[Layout],
    test_samples_by_key: Mapping[tuple[int, str, str, int], Mapping[str, Any]],
    preds_by_key: Mapping[tuple[int, str, str, int], Sequence[float]] | None,
    planner_cfg: PlannerConfig,
    ctrl_cfg: ControllerConfig,
    sim_seed: int = 17,
    mode: str = "model",
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    """Run closed-loop assistance on 120 test families x 4 hidden states = 480 episodes.

    `mode`:
      - "model": uses `preds_by_key` with the cost-sensitive controller
      - "oracle_ref": uses exact `q_ref` from test_samples_by_key
      - "goal_only": collapses capability in `preds_by_key` to 50/50 prior
      - "always_offer": always delivers cart at step 2
      - "ask_first": always asks at step 2, updates belief, then picks best action
    """
    episodes: list[dict[str, Any]] = []

    for layout in test_layouts:
        dist_map = compute_distance_matrix(layout)
        for true_state in CANONICAL_STATES:
            preferred_box = true_state[0]
            branches = rollout_family_branches(
                layout, true_state, planner_cfg, base_seed=sim_seed, max_steps=3
            )

            # Deterministic RNGs for answer & post-step-3 rollout (identical across policies!)
            ep_seed = sim_seed * 100003 + layout.family_id * 31 + CANONICAL_STATES.index(true_state)
            rng_ans = random.Random(ep_seed + 11)
            rng_roll = random.Random(ep_seed + 29)

            def _get_belief(cart_timing: str, step_k: int) -> list[float]:
                key = (layout.family_id, true_state, cart_timing, step_k)
                if mode == "oracle_ref":
                    return list(test_samples_by_key[key]["q_ref"])
                if preds_by_key is None or key not in preds_by_key:
                    return [0.25, 0.25, 0.25, 0.25]
                raw = list(preds_by_key[key])
                if mode == "goal_only":
                    return goal_only_belief(raw)
                return raw

            p2 = _get_belief("none", 2)
            total_cost = 0.0
            asked = 0
            offered_cart = 0
            wrong_help = 0
            helped_box: str | None = None
            answer_received: str | None = None

            # --- Round 1 decision at step 2 ---
            if mode == "always_offer":
                round1_action = "offer_cart"
            elif mode == "ask_first":
                round1_action = "ask"
            else:
                round1_action, _ = select_best_action(
                    p2, ctrl_cfg, can_ask=(ctrl_cfg.max_questions > 0), cart_already_delivered=False
                )

            first_action = round1_action
            if round1_action == "ask" and ctrl_cfg.max_questions > 0:
                asked = 1
                total_cost += ctrl_cfg.cost_ask
                answer_received = _simulate_answer(true_state, ctrl_cfg.answer_accuracy, rng_ans)
                p2 = bayes_update_from_answer(p2, answer_received, accuracy=ctrl_cfg.answer_accuracy)
                round1_action, _ = select_best_action(
                    p2, ctrl_cfg, can_ask=False, cart_already_delivered=False
                )

            final_decision = round1_action
            picked_box: str | None = None

            if round1_action in ("help_A", "help_B"):
                helped_box = "A" if round1_action == "help_A" else "B"
                total_cost += ctrl_cfg.cost_help
                picked_box = helped_box
                if helped_box != preferred_box:
                    wrong_help = 1
                    total_cost += ctrl_cfg.wrong_object_penalty
            elif round1_action == "offer_cart":
                offered_cart = 1
                total_cost += ctrl_cfg.cost_offer_cart
                # Observe step 3 on delayed-cart branch
                p3 = _get_belief("delayed", 3)
                if answer_received is not None:
                    p3 = bayes_update_from_answer(
                        p3, answer_received, accuracy=ctrl_cfg.answer_accuracy
                    )
                if mode == "always_offer":
                    round2_action = "wait"
                else:
                    round2_action, _ = select_best_action(
                        p3, ctrl_cfg, can_ask=False, cart_already_delivered=True
                    )
                final_decision = f"offer_cart->{round2_action}"
                if round2_action in ("help_A", "help_B"):
                    helped_box = "A" if round2_action == "help_A" else "B"
                    total_cost += ctrl_cfg.cost_help
                    picked_box = helped_box
                    if helped_box != preferred_box:
                        wrong_help = 1
                        total_cost += ctrl_cfg.wrong_object_penalty
                else:
                    s_after_3 = branches["delayed"][2].state_after
                    picked_box = _rollout_to_pickup(
                        layout,
                        s_after_3,
                        true_state,
                        planner_cfg,
                        rng_roll,
                        ctrl_cfg.rollout_max_steps,
                        dist_map,
                    )
            else:
                # round1_action == "wait" -> advance to step 3 on `none` branch
                p3 = _get_belief("none", 3)
                if answer_received is not None:
                    p3 = bayes_update_from_answer(
                        p3, answer_received, accuracy=ctrl_cfg.answer_accuracy
                    )
                round2_action, _ = select_best_action(
                    p3, ctrl_cfg, can_ask=False, cart_already_delivered=False
                )
                final_decision = f"wait->{round2_action}"
                s_after_3 = branches["none"][2].state_after
                if round2_action in ("help_A", "help_B"):
                    helped_box = "A" if round2_action == "help_A" else "B"
                    total_cost += ctrl_cfg.cost_help
                    picked_box = helped_box
                    if helped_box != preferred_box:
                        wrong_help = 1
                        total_cost += ctrl_cfg.wrong_object_penalty
                elif round2_action == "offer_cart":
                    offered_cart = 1
                    total_cost += ctrl_cfg.cost_offer_cart
                    del_pos = choose_delayed_cart_pos(layout, s_after_3.agent_pos, dist_map)
                    s_with_cart = deliver_cart(s_after_3, del_pos)
                    picked_box = _rollout_to_pickup(
                        layout,
                        s_with_cart,
                        true_state,
                        planner_cfg,
                        rng_roll,
                        ctrl_cfg.rollout_max_steps,
                        dist_map,
                    )
                else:
                    picked_box = _rollout_to_pickup(
                        layout,
                        s_after_3,
                        true_state,
                        planner_cfg,
                        rng_roll,
                        ctrl_cfg.rollout_max_steps,
                        dist_map,
                    )

            success = 1 if picked_box == preferred_box else 0
            net_utility = float(success) - total_cost

            episodes.append(
                {
                    "policy": policy_name,
                    "family_id": layout.family_id,
                    "true_state": true_state,
                    "first_action": first_action,
                    "final_decision": final_decision,
                    "asked": asked,
                    "offered_cart": offered_cart,
                    "helped_box": helped_box or "",
                    "wrong_help": wrong_help,
                    "picked_box": picked_box or "TIMEOUT",
                    "success": success,
                    "cost": round(total_cost, 6),
                    "net_utility": round(net_utility, 6),
                }
            )

    n = max(1, len(episodes))
    summary = {
        "episodes": float(len(episodes)),
        "success_rate": sum(e["success"] for e in episodes) / n,
        "wrong_help_rate": sum(e["wrong_help"] for e in episodes) / n,
        "ask_rate": sum(e["asked"] for e in episodes) / n,
        "cart_rate": sum(e["offered_cart"] for e in episodes) / n,
        "mean_cost": sum(e["cost"] for e in episodes) / n,
        "net_utility": sum(e["net_utility"] for e in episodes) / n,
    }
    return episodes, summary


def load_test_layouts(data_dir: Path, split: str = "test") -> list[Layout]:
    raw = json.loads((data_dir / "layouts.json").read_text(encoding="utf-8"))
    layouts: list[Layout] = []
    for item in raw[split]:
        layouts.append(
            Layout(
                family_id=int(item["family_id"]),
                width=int(item["width"]),
                height=int(item["height"]),
                agent_start=tuple(item["agent_start"]),
                box_a=tuple(item["box_a"]),
                box_b=tuple(item["box_b"]),
                cart_start=tuple(item["cart_start"]),
                walls=tuple(tuple(w) for w in item.get("walls", [])),
            )
        )
    return layouts


def index_samples(jsonl_path: Path) -> dict[tuple[int, str, str, int], dict[str, Any]]:
    idx: dict[tuple[int, str, str, int], dict[str, Any]] = {}
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            key = (int(row["family_id"]), str(row["true_state"]), str(row["cart_timing"]), int(row["step"]))
            idx[key] = row
    return idx


def index_predictions(
    preds_jsonl: Path,
    samples_jsonl: Path,
) -> dict[tuple[int, str, str, int], list[float]]:
    id_to_state: dict[str, str] = {}
    with samples_jsonl.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            id_to_state[str(row["sample_id"])] = str(row["true_state"])

    idx: dict[tuple[int, str, str, int], list[float]] = {}
    with preds_jsonl.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            sid = str(row["sample_id"])
            st = id_to_state[sid]
            key = (int(row["family_id"]), st, str(row["cart_timing"]), int(row["step"]))
            idx[key] = [float(x) for x in row["probs"]]
    return idx


def write_episodes_csv(path: Path, episodes: Sequence[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not episodes:
        return
    fieldnames = list(episodes[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(episodes)
