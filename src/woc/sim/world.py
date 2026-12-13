"""Grid-world environment representation, symmetry canonicalization, and transitions."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Iterable

Pos = tuple[int, int]  # (x, y), 0-indexed

ACTIONS: tuple[str, ...] = ("UP", "DOWN", "LEFT", "RIGHT", "STAY", "PICK_CART", "PICK_A", "PICK_B")
MOVE_DELTAS: dict[str, tuple[int, int]] = {
    "UP": (0, -1),
    "DOWN": (0, 1),
    "LEFT": (-1, 0),
    "RIGHT": (1, 0),
    "STAY": (0, 0),
}


@dataclass(frozen=True)
class Layout:
    """Static room layout shared across a matched scene family."""

    family_id: int
    width: int
    height: int
    agent_start: Pos
    box_a: Pos
    box_b: Pos
    cart_start: Pos
    walls: tuple[Pos, ...] = ()

    def in_bounds(self, pos: Pos) -> bool:
        return 0 <= pos[0] < self.width and 0 <= pos[1] < self.height

    def wall_set(self) -> frozenset[Pos]:
        return frozenset(self.walls)


@dataclass(frozen=True)
class WorldState:
    """Dynamic observable state at a given step."""

    agent_pos: Pos
    cart_present: bool
    cart_pos: Pos | None
    has_cart: bool
    picked_box: str | None = None  # "A" | "B" | None
    step: int = 0


def _dihedral_transforms(pos: Pos, w: int, h: int) -> list[Pos]:
    x, y = pos
    # For square grids all 8 symmetries apply; for non-square, use the 4 valid ones.
    if w == h:
        n = w - 1
        return [
            (x, y),
            (n - y, x),
            (n - x, n - y),
            (y, n - x),
            (n - x, y),
            (x, n - y),
            (y, x),
            (n - y, n - x),
        ]
    return [
        (x, y),
        (w - 1 - x, y),
        (x, h - 1 - y),
        (w - 1 - x, h - 1 - y),
    ]


def canonical_layout_signature(layout: Layout) -> tuple:
    """Return symmetry-invariant signature under rotations, mirrors, and A/B box swap."""
    w, h = layout.width, layout.height
    agent_t = _dihedral_transforms(layout.agent_start, w, h)
    a_t = _dihedral_transforms(layout.box_a, w, h)
    b_t = _dihedral_transforms(layout.box_b, w, h)
    cart_t = _dihedral_transforms(layout.cart_start, w, h)
    walls_t = [_dihedral_transforms(p, w, h) for p in layout.walls]

    candidates = []
    for k in range(len(agent_t)):
        wk = tuple(sorted(wt[k] for wt in walls_t))
        candidates.append((w, h, agent_t[k], a_t[k], b_t[k], cart_t[k], wk))
        # Also treat swapping box A and box B positions as equivalent family geometry
        candidates.append((w, h, agent_t[k], b_t[k], a_t[k], cart_t[k], wk))
    return min(candidates)


def compute_distance_matrix(layout: Layout) -> dict[Pos, dict[Pos, int]]:
    """All-pairs BFS shortest path distances respecting walls (supports OOD terrain)."""
    walls = layout.wall_set()
    free_cells = [
        (x, y)
        for x in range(layout.width)
        for y in range(layout.height)
        if (x, y) not in walls
    ]
    dist_map: dict[Pos, dict[Pos, int]] = {}
    for start in free_cells:
        d: dict[Pos, int] = {start: 0}
        q: deque[Pos] = deque([start])
        while q:
            cx, cy = q.popleft()
            cd = d[(cx, cy)]
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                nx, ny = cx + dx, cy + dy
                nxt = (nx, ny)
                if layout.in_bounds(nxt) and nxt not in walls and nxt not in d:
                    d[nxt] = cd + 1
                    q.append(nxt)
        dist_map[start] = d
    return dist_map


def legal_actions(layout: Layout, state: WorldState) -> list[str]:
    """Return physically valid actions from the current observable world state."""
    if state.picked_box is not None:
        return ["STAY"]

    walls = layout.wall_set()
    acts: list[str] = []
    ax, ay = state.agent_pos
    for act, (dx, dy) in MOVE_DELTAS.items():
        nx, ny = ax + dx, ay + dy
        nxt = (nx, ny)
        if layout.in_bounds(nxt) and nxt not in walls:
            acts.append(act)

    if state.cart_present and not state.has_cart and state.cart_pos == state.agent_pos:
        acts.append("PICK_CART")
    if state.agent_pos == layout.box_a:
        acts.append("PICK_A")
    if state.agent_pos == layout.box_b:
        acts.append("PICK_B")
    return acts


def apply_action(layout: Layout, state: WorldState, action: str) -> WorldState:
    """Apply a legal action and advance step counter by 1."""
    if action in MOVE_DELTAS:
        dx, dy = MOVE_DELTAS[action]
        nx, ny = state.agent_pos[0] + dx, state.agent_pos[1] + dy
        nxt = (nx, ny)
        if not layout.in_bounds(nxt) or nxt in layout.wall_set():
            raise ValueError(f"Illegal move {action} from {state.agent_pos}")
        new_cart_pos = nxt if state.has_cart else state.cart_pos
        return WorldState(
            agent_pos=nxt,
            cart_present=state.cart_present,
            cart_pos=new_cart_pos,
            has_cart=state.has_cart,
            picked_box=state.picked_box,
            step=state.step + 1,
        )
    if action == "PICK_CART":
        if not (state.cart_present and not state.has_cart and state.cart_pos == state.agent_pos):
            raise ValueError("Cannot PICK_CART in current state")
        return WorldState(
            agent_pos=state.agent_pos,
            cart_present=True,
            cart_pos=state.agent_pos,
            has_cart=True,
            picked_box=None,
            step=state.step + 1,
        )
    if action == "PICK_A":
        if state.agent_pos != layout.box_a:
            raise ValueError("Cannot PICK_A away from box A")
        return WorldState(
            agent_pos=state.agent_pos,
            cart_present=state.cart_present,
            cart_pos=state.cart_pos,
            has_cart=state.has_cart,
            picked_box="A",
            step=state.step + 1,
        )
    if action == "PICK_B":
        if state.agent_pos != layout.box_b:
            raise ValueError("Cannot PICK_B away from box B")
        return WorldState(
            agent_pos=state.agent_pos,
            cart_present=state.cart_present,
            cart_pos=state.cart_pos,
            has_cart=state.has_cart,
            picked_box="B",
            step=state.step + 1,
        )
    raise ValueError(f"Unknown action: {action!r}")


def deliver_cart(state: WorldState, cart_pos: Pos) -> WorldState:
    """Deliver a cart onto `cart_pos` (used for delayed cart intervention or assistant offer)."""
    if state.cart_present:
        return state
    return WorldState(
        agent_pos=state.agent_pos,
        cart_present=True,
        cart_pos=cart_pos,
        has_cart=False,
        picked_box=state.picked_box,
        step=state.step,
    )


def choose_delayed_cart_pos(
    layout: Layout,
    agent_pos: Pos,
    dist_map: dict[Pos, dict[Pos, int]],
) -> Pos:
    """Pick a deterministic reachable cell adjacent to (or at) the agent for delayed cart delivery."""
    # Prefer an adjacent cell on the way toward box A (not on top of A or B if possible),
    # falling back to agent_pos itself.
    walls = layout.wall_set()
    candidates: list[Pos] = []
    for dx, dy in ((0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)):
        p = (agent_pos[0] + dx, agent_pos[1] + dy)
        if layout.in_bounds(p) and p not in walls and p in dist_map:
            candidates.append(p)
    # Sort by: not on B, not on A, closer to box A, then coordinate tie-break
    candidates.sort(
        key=lambda p: (
            p == layout.box_b,
            p == layout.box_a,
            dist_map[p].get(layout.box_a, 999),
            p != agent_pos,
            p,
        )
    )
    return candidates[0] if candidates else agent_pos


def layout_is_connected(layout: Layout, dist_map: dict[Pos, dict[Pos, int]]) -> bool:
    """Ensure agent can reach A, B, and cart_start."""
    if layout.agent_start not in dist_map:
        return False
    d = dist_map[layout.agent_start]
    return layout.box_a in d and layout.box_b in d and layout.cart_start in d


def manhattan(a: Pos, b: Pos) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def distinct_positions(positions: Iterable[Pos]) -> bool:
    pts = list(positions)
    return len(pts) == len(set(pts))
