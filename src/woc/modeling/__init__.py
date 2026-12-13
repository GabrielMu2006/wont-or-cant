"""[同学 3/4] Qwen3-4B-Instruct-2507 LoRA 训练、测速与批量推理管线。"""

from .infer import run_hf_inference, run_mock_inference
from .prompts import OPTION_TOKENS, format_prompt
from .train import canonical_target_distribution, estimate_total_hours, truncate_by_token_budget

__all__ = [
    "OPTION_TOKENS",
    "canonical_target_distribution",
    "estimate_total_hours",
    "format_prompt",
    "run_hf_inference",
    "run_mock_inference",
    "truncate_by_token_budget",
]
