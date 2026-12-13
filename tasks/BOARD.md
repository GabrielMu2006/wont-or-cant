# Multi-Agent Task Board (`tasks/BOARD.md`)

> Project: `wont-or-cant` | Sprint: `48h-preliminary`
> **Auto-generated from `tasks/tasks.json`**. Do not edit manually; Integrator updates via `python scripts/agent_ops.py complete <ID> --pr <NUM>`.

## Live DAG Status

| ID | State | Role | Depends On | PR | Title | Owned Paths |
| :---: | :---: | :--- | :--- | :---: | :--- | :--- |
| **T01** | `READY` | `role:sim` | — | — | Grid-world simulator, stochastic planner, and exact posterior q_t | `src/woc/sim/world.py`, `src/woc/sim/planner.py`, `src/woc/sim/posterior.py`, `src/woc/sim/__init__.py`, `configs/sim_v1.yaml`, `tests/test_sim.py` |
| **T02** | `BLOCKED` | `role:sim` | T01 | — | Matched scene-family dataset generator (100 pilot + 400 formal + 5 pools) | `src/woc/sim/dataset.py`, `src/woc/sim/renderer.py`, `scripts/build_data.py`, `tests/test_dataset.py` |
| **T03** | `READY` | `role:controller` | — | — | Q3 cost-sensitive closed-loop controller and 4 reference baselines | `src/woc/controller/policy.py`, `src/woc/controller/closed_loop.py`, `src/woc/controller/__init__.py`, `configs/controller_v1.yaml`, `scripts/run_closed_loop.py`, `tests/test_controller.py` |
| **T04** | `READY` | `role:modeling` | — | — | Zero-shot prompts (direct/multi) and 4-option logit inference pipeline | `src/woc/modeling/prompts.py`, `src/woc/modeling/infer.py`, `src/woc/modeling/__init__.py`, `scripts/run_infer.py`, `tests/test_infer.py` |
| **T05** | `BLOCKED` | `role:modeling` | T04 | — | Qwen3-4B BF16 LoRA equal-token-budget trainer and batch runner | `src/woc/modeling/train.py`, `configs/train_base.yaml`, `scripts/run_train.py`, `scripts/run_night.py`, `tests/test_train_smoke.py` |
| **T06** | `READY` | `role:eval` | — | — | Metrics (D/Brier/KL/Q1 diagnostics) and family-level 5,000x paired bootstrap | `src/woc/eval/metrics.py`, `src/woc/eval/bootstrap.py`, `src/woc/eval/__init__.py`, `scripts/score.py`, `tests/test_eval.py` |
| **T07** | `BLOCKED` | `role:eval` | T03, T06 | — | Error analysis and offline interactive HTML demo generator | `src/woc/eval/report.py`, `scripts/build_report.py`, `tests/test_report.py` |
| **T08** | `BLOCKED` | `role:integrator` | T02, T03, T05, T06 | — | 48h Preliminary GPU run on rented 4090 and locked results audit | `configs/runs/*`, `results/*` |

## Acceptance Criteria

### T01 (`READY`): Grid-world simulator, stochastic planner, and exact posterior q_t
- Deterministic seeded grid-world + softmax planner supporting AL/AH/BL/BH and none/start/delayed cart
- Exact Bayesian posterior q_t(h) using only evidence up to step t, summing to 1.0
- Unit tests verifying delayed-cart evidence update shifts posterior toward true state

### T02 (`BLOCKED`): Matched scene-family dataset generator (100 pilot + 400 formal + 5 pools)
- 100 pilot families disjoint from 400 formal families (240/40/120), deduped under rotation/mirror/box-swap
- Text prefix renderer passes strict anti-leakage tests (no true_state, future steps, or future cart timing)
- Builds IS/RS/IH/RH/MS pools and validates every row with woc.schema.validate_prefix_sample

### T03 (`READY`): Q3 cost-sensitive closed-loop controller and 4 reference baselines
- Cost-sensitive controller supporting wait/ask(max 1, 90% acc)/offer_cart/help_A/help_B with configurable costs
- Implements always_offer, ask_first, goal_only, and oracle_ref baselines
- Reuses step-2/step-3 predictions from preds_test.jsonl cleanly (480 episodes per policy)

### T04 (`READY`): Zero-shot prompts (direct/multi) and 4-option logit inference pipeline
- Extracts 4 single-token option logits, normalizes, and unshuffles via woc.schema.unshuffle_probs
- Supports direct & multi zero-shot prompts plus LoRA adapter loading
- CPU mock-model unit tests pass and emit valid SPEC.md PredictionRecord JSONL

### T05 (`BLOCKED`): Qwen3-4B BF16 LoRA equal-token-budget trainer and batch runner
- Supports soft posterior CE (IS/RS/MS) and hard one-hot CE (IH/RH) under exact equal token budget (<300 tok delta)
- Includes throughput benchmark command, resume-safe batch runner, and SwanLab/W&B + record.json logging
- Tiny dummy-model smoke test runs on CPU in tests/test_train_smoke.py

### T06 (`READY`): Metrics (D/Brier/KL/Q1 diagnostics) and family-level 5,000x paired bootstrap
- Computes joint error D, Brier, KL, update error, B_excess, and L_shortfall
- Family-level paired bootstrap (5,000 resamples, 95% CI) never treating same-family prefixes as independent
- Outputs summary.csv and paired.csv validated by unit tests on synthetic data

### T07 (`BLOCKED`): Error analysis and offline interactive HTML demo generator
- Extracts improved vs failure episodes (judgment improved but action unchanged, extra cost without gain)
- Generates self-contained offline report.html with no external CDN dependency

### T08 (`BLOCKED`): 48h Preliminary GPU run on rented 4090 and locked results audit
- Q1 zero-shot (direct/multi) + Q2 equal-budget 5-group LoRA (IS/RS/IH/RH/MS) + Q3 closed-loop completed
- All record.json files have clean git_commit, matching data_version, and traceable summary.csv / paired.csv
