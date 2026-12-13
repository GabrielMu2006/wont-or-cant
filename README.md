# Won't or Can't?

**Won't or Can't? Learning to Separate Goals from Capabilities with Executable Interventions**

本仓库已包含**完整可运行的 v1 原始基线代码**（模拟器 + 400 族数据生成 + Qwen3-4B BF16 LoRA 训练/推理 + Q3 闭环控制器 + 按族配对 Bootstrap + 离线 HTML 报告）。五位同学直接拉库，通过各自的 AI 智能体按下方 **5 条正交赛道** 自由探索优化；有明确提升的改进提 PR 合并，最终用合并后的最优版本在云端 4090 上一次性跑完正式测试集。

---

## 1. 五条正交探索赛道（互不冲突、改进可叠加）

每条赛道修改的文件完全隔离，确保五位同学的提升**正交叠加、绝不互相抵消**：

| 赛道 | 探索方向 | 独占修改文件 | 核心优化目标（只看 `val` 集评估） |
| :---: | :--- | :--- | :--- |
| **Track 1** | **环境与数据校准** | `configs/sim_v1.yaml`, `src/woc/sim/world.py`, `src/woc/sim/planner.py`, `src/woc/sim/dataset.py` | 校准 $\beta$/代价使环境处于“黄金混淆区间”（`oracle_ref` 净收益高、递车后 `AL` 后验清晰翻转）、检查 `MS` 难度匹配对齐度、丰富 OOD 变体（*前 6~8 小时优先定版并冻结数据*） |
| **Track 2** | **文本渲染与 Prompt 工程** | `src/woc/sim/renderer.py`, `src/woc/modeling/prompts.py` | 优化场景/日志的文本表达（严格防泄露）和 `direct`/`multi`/`train` 提示词格式，提升模型对空间距离与推车因果的理解（同时确认 Q1 混淆非提示词 bug） |
| **Track 3** | **LoRA 训练与超参优化** | `configs/train_base.yaml`, `src/woc/modeling/train.py`, `src/woc/modeling/infer.py` | 在**等 token 预算**前提下，探索更优 LoRA 配置（如 `r/alpha`、加上 MLP `gate/up/down_proj`）、学习率/调度、batch size 与推理加速，压低 `val` 上 `IS` 的 $D$ / KL / Brier |
| **Track 4** | **Q3 闭环控制器优化** | `configs/controller_v1.yaml`, `src/woc/controller/policy.py`, `src/woc/controller/closed_loop.py` | 改进代价敏感 VOI 决策逻辑（如引入步数/距离紧迫度、延迟递车成功率估计）与成本敏感度分析，在同等推断精度下提升 `net_utility`、降低 `wrong_help_rate` |
| **Track 5** | **误差分析、图表与合并把关** | `src/woc/eval/metrics.py`, `src/woc/eval/bootstrap.py`, `src/woc/eval/report.py`, `scripts/score.py` | 深化失败案例自动归因、完善 NeurIPS 风格表格/可视化与离线 `report.html`；同时把关其他赛道的 PR（核验 `val` 真实提分、无泄露、无跨边界修改）并执行合并 |

---

## 2. 极简认领、热更新与共享 4090 规则（直接提 Issue，不改 README）

**严禁通过改 README 划勾来认领**。统一用 **GitHub Issues** 当实时看板与热更新公告板：

1. **开工前 & 提 PR 前必跑（零配置，无需 `gh`）**：
   运行 `python scripts/check_board.py`，1 秒实时拉取：置顶公告（最新 DDL / 热更新）、全部 Open `[Claim]` Issues、Open PR 最新 Review 审稿意见、以及本地是否落后于 `origin/main`。若提示落后，先 `git fetch origin && git merge origin/main`。
2. **自由多探索 & 完成后跨赛道认领**：
   新建 Issue 认领，标题格式 `[Claim] Track <1~5> - <你要探索的具体方向>`。鼓励多次尝试不同思路；完成当前任务后可自由认领其他空闲 Track 或下一轮优化（避开已有 Open `[Claim]` 即可）。
3. **有效才提 PR，无效关 Issue 留记录**：
   - 在 **`val`（40 族）** 上有明确提升且 `pytest -v` 通过 → 开分支提 PR（写 `Closes #<Issue号>` 和 `val` 对比表），提完继续通过 `check_board.py` 留意审稿意见。
   - 实测无提升 → 不提 PR，直接关 Issue 留一句原因帮队友避坑。
4. **共享 4090 调优与关键 DDL**：
   - **代码改进 PR 截止：`12-14 18:00`** → **`12-14 19:00` 正式集中跑实验** → **`12-15 23:59` 提交报告**（详见置顶 **Issue #4**）。
   - 代码调优阶段允许使用团队共享 4090（通过 `scripts/gpu_ctl.py` 开关机，密钥与登录方式见团队群私发补充文件，**严禁提交 `.env` 到公开仓库**），严格遵守**先来后到、占用就等、绝不打断**原则。

> **AI 智能体协作说明**：所有队友的 AI 启动前请先读 [`AGENTS.md`](./AGENTS.md) 和 [`SPEC.md`](./SPEC.md)。

---

## 3. 快速运行

### 本地开发机（纯 CPU / 4060 笔记本，0 租卡成本）
```bash
git clone https://github.com/tansir2024-coder/wont-or-cant.git
cd wont-or-cant
pip install -e ".[cpu,dev]"
pytest -v

# 一键跑通本地基线（生成数据 -> Mock 推理与闭环 -> 出表与离线 report.html）
python scripts/build_data.py --config configs/sim_v1.yaml --out data
python scripts/run_night.py --plan five --backend mock --data-dir data/data-v1-prelim --split val --out runs/val_mock --results-dir results/val_mock
python scripts/score.py --data-dir data/data-v1-prelim --run-dir runs/val_mock --split val --out-dir results/val_mock
```

### 云端租卡（推荐单张 RTX 4090 24GB，最优方案合入 `main` 后运行）
```bash
git clone https://github.com/tansir2024-coder/wont-or-cant.git
cd wont-or-cant

# 1. 一键装 GPU 环境并拉取 Qwen3-4B-Instruct-2507（默认走 hf-mirror）
bash scripts/cloud_setup.sh --download-model

# 2. 生成定版数据
python scripts/build_data.py --config configs/sim_v1.yaml --out data

# 3. 跑完五组等预算 BF16 LoRA + 零样本 + 480 局闭环评测（支持断电续跑）
python scripts/run_night.py --plan five --backend hf --tokens 800000 --seed 17 \
  --local /root/autodl-tmp/models/Qwen3-4B-Instruct-2507 \
  --data-dir data/data-v1-prelim --split test \
  --out runs/prelim_s17 --results-dir results/prelim_s17

# 4. 出最终论文表（summary.csv / paired.csv）与交互演示（report.html）
python scripts/score.py --data-dir data/data-v1-prelim --run-dir runs/prelim_s17 --split test --out-dir results/prelim_s17

# 5. 提交轻量 results/ 回 GitHub 并立即关机停费！
git add results/prelim_s17 configs/
git commit -m "exp: add prelim_s17 4090 results"
git push
```
