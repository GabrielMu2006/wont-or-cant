"""[同学 5] 评测指标、按族配对 Bootstrap、误差分析与离线交互 Demo 生成。"""

from .bootstrap import paired_family_bootstrap
from .metrics import brier_score, compute_family_inference_metrics, joint_squared_error, kl_divergence
from .report import build_offline_html_report

__all__ = [
    "brier_score",
    "build_offline_html_report",
    "compute_family_inference_metrics",
    "joint_squared_error",
    "kl_divergence",
    "paired_family_bootstrap",
]
