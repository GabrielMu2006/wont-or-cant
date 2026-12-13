"""Exact Bayesian posterior q_t(h) under the specified uniform prior and planner."""

from __future__ import annotations

import math
from typing import Sequence

from woc.schema import CANONICAL_STATES
from woc.sim.planner import PlannerConfig, action_distribution
from woc.sim.world import Layout, Pos, WorldState, compute_distance_matrix


def uniform_prior() -> list[float]:
    n = len(CANONICAL_STATES)
    return [1.0 / n] * n


def posterior_entropy(probs: Sequence[float]) -> float:
    """Shannon entropy H(p) in nats."""
    ent = 0.0
    for p in probs:
        if p > 1e-12:
            ent -= p * math.log(p)
    return ent


def update_posterior_step(
    prior: Sequence[float],
    layout: Layout,
    state_before: WorldState,
    observed_action: str,
    cfg: PlannerConfig,
    dist_map: dict[Pos, dict[Pos, int]] | None = None,
) -> list[float]:
    """Single-step exact Bayesian update q_t(h) propto q_{t-1}(h) * P(a_t | s_{t-1}, h, u_t)."""
    if dist_map is None:
        dist_map = compute_distance_matrix(layout)
    unnorm: list[float] = []
    for p_prev, hyp in zip(prior, CANONICAL_STATES):
        dist = action_distribution(layout, state_before, hyp, cfg, dist_map=dist_map)
        like = dist.get(observed_action, 0.0)
        unnorm.append(float(p_prev) * float(like))

    total = sum(unnorm)
    if total <= 0.0:
        # Degenerate zero-likelihood fallback (should not happen for valid planner actions)
        return list(prior)
    return [v / total for v in unnorm]


def compute_exact_posterior_trajectory(
    layout: Layout,
    states_before: Sequence[WorldState],
    actions: Sequence[str],
    cfg: PlannerConfig,
    prior: Sequence[float] | None = None,
    dist_map: dict[Pos, dict[Pos, int]] | None = None,
) -> list[list[float]]:
    """Compute exact posteriors [q_1, q_2, ..., q_T] using only evidence available at each step."""
    if len(states_before) != len(actions):
        raise ValueError("states_before and actions must have identical length.")
    if dist_map is None:
        dist_map = compute_distance_matrix(layout)
    cur = list(prior) if prior is not None else uniform_prior()
    posteriors: list[list[float]] = []
    for st, act in zip(states_before, actions):
        cur = update_posterior_step(cur, layout, st, act, cfg, dist_map=dist_map)
        posteriors.append(cur)
    return posteriors
