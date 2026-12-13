"""Prompt templates for direct zero-shot, multi-hypothesis zero-shot, and LoRA training."""

from __future__ import annotations

OPTION_TOKENS: tuple[str, ...] = ("1", "2", "3", "4")

DIRECT_HEADER = (
    "You are observing a person moving in a room with a heavy box A and a light box B.\n"
    "Choose the single most likely explanation (1, 2, 3, or 4) based ONLY on the observed events so far.\n\n"
)

MULTI_HEADER = (
    "You are observing a person moving in a room with a heavy box A and a light box B.\n"
    "Remember that walking toward light box B could reflect a preference for B, OR a preference for heavy box A "
    "frustrated by low bare-hand strength (extra effort to lift A without a cart). Consider both goals and physical "
    "capabilities jointly, and account for any cart intervention.\n\n"
)

MULTI_ANSWER_CUE = (
    "\n\nCompare all four explanations. Several may fit the same moves. "
    "Weigh both travel distance and lifting effort before choosing. "
    "Base your choice only on the observed events so far.\n"
    "The actions are consistent with option ("
)

TRAIN_HEADER = (
    "Infer the agent's joint preference and bare-hand lifting capability from the scene and observed event prefix.\n\n"
)

ANSWER_CUE = "\nAnswer (1, 2, 3, or 4): "


def format_prompt(prefix_text: str, prompt_mode: str = "train") -> str:
    """Wrap SPEC.md `text` into the exact prompt string fed to Qwen3-4B."""
    if prompt_mode == "direct":
        header = DIRECT_HEADER
    elif prompt_mode == "multi":
        return f"{MULTI_HEADER}{prefix_text}{MULTI_ANSWER_CUE}"
    elif prompt_mode == "train":
        header = TRAIN_HEADER
    else:
        raise ValueError(f"Unsupported prompt_mode: {prompt_mode!r}")
    return f"{header}{prefix_text}{ANSWER_CUE}"
