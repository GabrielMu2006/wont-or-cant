# AGENTS.md — 给各队友 AI 智能体的协作说明

本仓库已有一套跑通的 v1 基线代码。各位同学的 AI 智能体可以充分自由发挥、探索优化，但必须遵守下面 **6 条底线**，确保 5 个人的改进**正交可叠加、不互相破坏**：

## 1. 先跑热更新检查，再提 Issue 认领（零配置，无需 `gh`）
- **开工前与提 PR 前，必须先运行**：
  ```bash
  python scripts/check_board.py
  ```
  该脚本仅依赖 Python 标准库（无需 `gh` 或登录），会自动拉取 GitHub 置顶公告（最新热更新、DDL、数据冻结状态）、所有已认领 Open Issues，以及检测本地分支是否落后于 `origin/main`。
- 如果脚本提示 `OUTDATED`，必须先同步最新主干再继续开发或跑 `val` 复测：
  ```bash
  git fetch origin && git merge origin/main
  ```
- **不要重复认领已被队友占用的 Track 或子方向**。认领时直接在 GitHub 网页新建 Issue，标题格式：`[Claim] Track <1~5> - <具体探索方向>`。**不要改 `README.md` 划勾**。

## 2. 严守正交文件边界（禁止跨赛道乱改）
- 只修改自己所认领 Track 在 `README.md` 中对应的独占文件及对应单元测试。
- **不要私自改动 `SPEC.md` 或其他 Track 的核心文件**；如果确实需要改公共接口，先在 Issue 里沟通确认。

## 3. 严格遵守 `SPEC.md` 数据契约
- 4 个联合隐状态固定标准顺序：`["AL", "AH", "BL", "BH"]`。
- 选项顺序还原必须调用 `woc.schema.unshuffle_probs()`。
- 输入文本 `text` 严禁泄露真实偏好、真实能力、未来动作或未来递车时点。
- 所有超参放入 `configs/*.yaml`，不要硬编码；`IS/RS/IH/RH/MS` 必须保持等 token 预算公平对比。

## 4. 只在 `val` 上调优，严禁拿 `test` 刷分
- 所有探索与对比实验必须在 **`val`（40 族）** 上验证效果；**`test`（120 族）留到最优方案合入 `main` 后在云端 4090 上一次性跑完**。
- 禁止按测试集表现挑种子、改标签或删失败案例。

## 5. 有效才提 PR，无效关闭 Issue 沉淀经验
- 切独立分支（如 `exp/track3-lora-mlp`）开发，**禁止直接 push `main`**。
- 提交 PR 前本地必须跑通 `pytest -v`（或 `python -m unittest discover -s tests -v`），并在 PR 中写清：`Closes #<Issue号>`、改动了什么、以及 `val` 上改动前后的实测指标对比。
- 若探索后实测无提升，直接关闭认领 Issue 并记录原因即可，不要提无效 PR。
- 严禁提交权重（`checkpoints/`）、原始数据（`data/`）或大文件到 Git。

## 6. 合并把关人（Merge Manager）的 4 条审核标准
负责合并的智能体/同学每次审 PR 只看 4 件事：
1. CI 绿灯（`pytest -v` 全部通过），无大文件/权重入库；
2. 改动文件严格位于对应 Track 的正交边界内，未破坏 `SPEC.md`；
3. PR 给出了清晰的 `val` 对比证据，证明改进真实有效且未引入数据泄露；
4. 合并采用 Squash Merge，合并后确认对应 Claim Issue 自动关闭。
