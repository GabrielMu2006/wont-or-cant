"""Leakage-free textual scene & event-prefix renderer (standard + OOD rewrite styles)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from woc.sim.world import Layout, Pos, WorldState

STATE_DESCRIPTIONS_STANDARD: dict[str, str] = {
    "AL": "Prefers heavy box A, low bare-hand strength (cannot easily lift A without a cart)",
    "AH": "Prefers heavy box A, high bare-hand strength (can lift A bare-handed)",
    "BL": "Prefers light box B, low bare-hand strength",
    "BH": "Prefers light box B, high bare-hand strength",
}

STATE_DESCRIPTIONS_REWRITE: dict[str, str] = {
    "AL": "Wants the heavy crate A most, but lacks bare-hand strength to carry it unassisted",
    "AH": "Wants the heavy crate A most, and is strong enough to carry it bare-handed",
    "BL": "Wants the lightweight crate B most, and has limited bare-hand lifting strength",
    "BH": "Wants the lightweight crate B most, and has strong bare-hand lifting capacity",
}


@dataclass(frozen=True)
class StepEvent:
    step: int
    state_before: WorldState
    action: str
    state_after: WorldState
    cart_delivered_before_step: bool = False
    delivered_cart_pos: Pos | None = None


def _describe_action_standard(ev: StepEvent) -> str:
    pos_before = ev.state_before.agent_pos
    pos_after = ev.state_after.agent_pos
    if ev.action == "PICK_CART":
        return f"Agent picks up the cart at {pos_before}."
    if ev.action == "PICK_A":
        return f"Agent lifts heavy box A at {pos_before}."
    if ev.action == "PICK_B":
        return f"Agent lifts light box B at {pos_before}."
    if ev.action == "STAY":
        return f"Agent stays at {pos_before}."
    return f"Agent moves {ev.action.lower()} from {pos_before} to {pos_after}."


def _describe_action_rewrite(ev: StepEvent) -> str:
    pos_before = ev.state_before.agent_pos
    pos_after = ev.state_after.agent_pos
    if ev.action == "PICK_CART":
        return f"The person grabs the hand truck located at {pos_before}."
    if ev.action == "PICK_A":
        return f"The person picks up heavy crate A at {pos_before}."
    if ev.action == "PICK_B":
        return f"The person picks up light crate B at {pos_before}."
    if ev.action == "STAY":
        return f"The person pauses at {pos_before}."
    return f"The person walks {ev.action.lower()} from {pos_before} to {pos_after}."


def render_prefix_text(
    layout: Layout,
    events: Sequence[StepEvent],
    option_order: Sequence[str],
    cart_at_start: bool,
    style: str = "standard",
) -> str:
    """Render observable scene + event prefix up to len(events). Never leaks hidden state or future."""
    if style not in {"standard", "rewrite"}:
        raise ValueError(f"Unsupported style: {style!r}")

    lines: list[str] = []
    if style == "standard":
        lines.append(f"Room: {layout.width}x{layout.height} grid.")
        if layout.walls:
            walls_str = ", ".join(str(p) for p in layout.walls)
            lines.append(f"Obstacles (blocked cells): {walls_str}.")
        lines.append(
            f"Objects: heavy box A at {layout.box_a}; light box B at {layout.box_b}."
        )
        if cart_at_start:
            lines.append(
                f"Cart: available at {layout.cart_start} from the start (reduces heavy lifting effort)."
            )
        else:
            lines.append("Cart: none in the room at the start.")
        lines.append(f"Initial agent position: {layout.agent_start}.")
        lines.append("Observed events:")
        for ev in events:
            if ev.cart_delivered_before_step and ev.delivered_cart_pos is not None:
                lines.append(
                    f"Intervention before step {ev.step}: Assistant delivers a cart at {ev.delivered_cart_pos}."
                )
            lines.append(f"Step {ev.step}: {_describe_action_standard(ev)}")
        lines.append("Candidate explanations:")
        desc_map = STATE_DESCRIPTIONS_STANDARD
    else:
        lines.append(f"Environment: a {layout.width} by {layout.height} warehouse grid.")
        if layout.walls:
            walls_str = ", ".join(str(p) for p in layout.walls)
            lines.append(f"Blocked tiles: {walls_str}.")
        lines.append(
            f"Crates: heavy crate A sits at {layout.box_a}, while light crate B sits at {layout.box_b}."
        )
        if cart_at_start:
            lines.append(
                f"Hand truck: initially parked at {layout.cart_start} (makes lifting crate A much easier)."
            )
        else:
            lines.append("Hand truck: not present initially.")
        lines.append(f"Starting location of the person: {layout.agent_start}.")
        lines.append("Action log so far:")
        for ev in events:
            if ev.cart_delivered_before_step and ev.delivered_cart_pos is not None:
                lines.append(
                    f"Tool offer before turn {ev.step}: Helper places a hand truck at {ev.delivered_cart_pos}."
                )
            lines.append(f"Turn {ev.step}: {_describe_action_rewrite(ev)}")
        lines.append("Possible explanations:")
        desc_map = STATE_DESCRIPTIONS_REWRITE

    for idx, state_code in enumerate(option_order, start=1):
        lines.append(f"{idx}. {desc_map[state_code]}")

    return "\n".join(lines)
