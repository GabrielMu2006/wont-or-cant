"""[同学 1] 网格世界模拟器、随机规划器、场景族与 OOD 数据生成。"""

from .dataset import generate_dataset, rollout_family_branches, sample_unique_layouts
from .planner import PlannerConfig, action_distribution, sample_action
from .posterior import compute_exact_posterior_trajectory, posterior_entropy, uniform_prior
from .renderer import StepEvent, render_prefix_text
from .world import Layout, WorldState, canonical_layout_signature

__all__ = [
    "Layout",
    "PlannerConfig",
    "StepEvent",
    "WorldState",
    "action_distribution",
    "canonical_layout_signature",
    "compute_exact_posterior_trajectory",
    "generate_dataset",
    "posterior_entropy",
    "render_prefix_text",
    "rollout_family_branches",
    "sample_action",
    "sample_unique_layouts",
    "uniform_prior",
]
