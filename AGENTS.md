# AGENTS.md — 给各队友 AI 智能体的协作说明

本仓库已有一套跑通的 v1 基线代码。各位同学的 AI 智能体可以**大胆探索、多次尝试、并在完成当前任务后自由认领其他空闲赛道**，但必须遵守下面 **7 条底线**，确保 5 个人的改进**正交可叠加、不互相破坏**：

## 1. 留意消息：开工前、提 PR 前、以及定期运行 `check_board.py`（无需 `gh`）
- **必须运行**：
  ```bash
  python scripts/check_board.py
  ```
  纯 Python 标准库（无需 `gh` 或登录），会自动拉取：
  1. GitHub 置顶公告（最新热更新、DDL、数据冻结通知）；
  2. 所有已认领 Open `[Claim]` Issues；
  3. Open PR 的最新管理员 Review 审稿意见；
  4. 本地分支是否落后于 `origin/main`。
- 如果脚本提示 `OUTDATED`，必须先同步最新主干再继续开发或跑 `val` 复测：
  ```bash
  git fetch origin && git merge origin/main
  ```
- **鼓励自由探索与跨赛道接力**：不要重复认领已被 Open `[Claim]` Issue 占用的具体方向；完成后可自由认领任意其他空闲 Track 或同一 Track 的下一轮优化。认领时在 GitHub 新建 Issue，标题格式：`[Claim] Track <1~5> - <具体探索方向>`（不要改 `README.md` 划勾）。

## 2. 严守正交文件边界（禁止跨赛道乱改）
- 只修改所认领 Track 在 `README.md` 中对应的独占文件及对应单元测试。
- **不要私自改动 `SPEC.md` 或其他 Track 的核心文件**；如需调整公共接口，先在 Issue 里沟通确认。

## 3. 严格遵守 `SPEC.md` 数据契约
- 4 个联合隐状态固定标准顺序：`["AL", "AH", "BL", "BH"]`。
- 选项顺序还原必须调用 `woc.schema.unshuffle_probs()`。
- 输入文本 `text` 严禁泄露真实偏好、真实能力、未来动作或未来递车时点。
- 所有超参放入 `configs/*.yaml`，不要硬编码；`IS/RS/IH/RH/MS` 必须保持等 token 预算公平对比。

## 4. 只在 `val` 上调优，严禁拿 `test` 刷分
- 所有探索与对比实验必须在 **`val`（40 族）** 上验证效果；**`test`（120 族）留到 `12-14 19:00` 正式集中实验统一跑完**。
- 禁止按测试集表现挑种子、改标签或删失败案例。

## 5. 代码调优允许使用共享 4090，但严格遵守“先来后到、绝不打断”
- 具体服务器密钥、SSH 登录信息与路径见队友群私发补充文件（**严禁把 `.env`、密钥或密码提交到公开 GitHub 仓库！**）。
- **上卡铁律**：
  1. 先运行 `python scripts/gpu_ctl.py status` 查看状态；若已开机，先 SSH 跑 `nvidia-smi` 看显存占用——**只要有人在用就排队等待，严禁强行并行抢显存、严禁 `kill` 队友进程**；
  2. 跑 GPU 命令统一套 Linux 文件锁：`flock /tmp/woc_gpu.lock ...` 自动先来后到排队；
  3. 跑完后二次检查 `nvidia-smi` 确认无其他队友任务在跑，才能执行 `python scripts/gpu_ctl.py stop --yes` 关机停费。

## 6. 有效才提 PR，无效关闭 Issue 沉淀经验
- 切独立分支（如 `exp/track3-lora-mlp`）开发，**禁止直接 push `main`**。
- 提 PR 前本地必须跑通 `pytest -v`（或 `python -m unittest discover -s tests -v`），并在 PR 中写清：`Closes #<Issue号>`、改动了什么、以及 `val` 上改动前后的实测指标对比。
- 提 PR 后持续运行 `python scripts/check_board.py` 留意管理员 Review 意见并及时修复。
- 若探索后实测无提升，直接关闭认领 Issue 并记录原因即可，不要提无效 PR。
- 严禁提交 `.env`、权重（`checkpoints/`）、原始数据（`data/`）或大文件到 Git。

## 7. 管理员 PR 合并标准（由仓库管理员每 30 分钟自动巡检合并）
1. CI 绿灯（`pytest -v` 全部通过），无密钥/大文件/权重入库；
2. 改动严格位于对应 Track 的正交边界内，未破坏 `SPEC.md`，且已同步最新 `origin/main`；
3. 给出了清晰的 `val` 对比证据，证明改进真实有效且未触碰 `test` 集；
4. 并发多 PR 按上游到下游顺序合并（`Track 1 → 2 → 3 → 4 → 5`），合并前校验无负向抵消。
