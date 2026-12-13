# AGENTS.md — 多智能体 GitHub 协作协议（总入口）

任何接入本仓库的 AI 智能体（Claude Code / Cursor / Antigravity / Codex 等），启动后的第一件事是先读本文件与 `SPEC.md`，确认自己是 **Worker Agent（执行智能体）** 还是 **Integrator Agent（合并管理智能体）**。

- **合并管理员（Integrator Agent）**：请直接转读并严格执行 [`INTEGRATOR.md`](./INTEGRATOR.md)。
- **执行智能体（Worker Agent）**：请严格遵守下方完整流程。

---

## 一、Worker Agent 标准工作流（认领 → 开发 → 交接 → 提 PR）

### Step 1：查看可认领任务
运行：
```bash
python scripts/agent_ops.py next
```
只能认领状态为 **`READY`**（所有前置依赖已 `done`）的任务，严禁跳过依赖直接开工。

### Step 2：认领任务并切独立分支（禁止写 `main`）
1. 在 GitHub 对应 Issue 下评论 `Claimed by <agent-id>` 并将标签从 `status:open` 改为 `status:claimed`（如已配 `gh` CLI，可用 `gh issue comment` / `gh issue edit`）。
2. 从最新 `main` 切分支，命名严格为：
   ```bash
   git fetch origin && git checkout -b agent/<agent-id>/<task-id> origin/main
   ```
   例如：`agent/sim-01/T01`

### Step 3：严格在文件边界内开发
- 只允许修改 `tasks/tasks.json` 中该任务 `owned_paths` 声明的文件范围（以及对应的测试文件）。
- **严禁修改 `SPEC.md`、`tasks/tasks.json`、`tasks/BOARD.md` 或其他智能体负责的模块**（这些文件归 Integrator 独占，避免合并冲突）。
- 严格遵守 `SPEC.md` 中的标准顺序 `["AL", "AH", "BL", "BH"]`、JSON 字段名与防泄露要求。
- 所有超参必须放进 `configs/*.yaml`，不得硬编码。
- 选项顺序还原强制调用 `woc.schema.unshuffle_probs()`。
- 严禁提交权重（`checkpoints/`）、原始数据（`data/`）或 >5MB 大文件。

### Step 4：写交接文件（强制）
复制 `handoffs/TEMPLATE.md`，创建：
```text
handoffs/<TASK_ID>_<short_slug>.md
```
例如：`handoffs/T01_gridworld_sim.md`。必须如实填写：
- 改动文件与核心入口命令
- 实际运行的验证命令与输出摘要
- 供下游智能体调用的函数签名/文件路径
- 已知限制或需要升级给 Integrator 拍板的问题

### Step 5：提交前自检 & 提 PR
在本地运行自动门禁检查，必须全部 PASS 才能提 PR：
```bash
python scripts/agent_ops.py verify-pr --task <TASK_ID>
```
通过后推送分支并创建 PR（标题格式：`[<TASK_ID>] <简短中文/英文描述>`），按 `.github/PULL_REQUEST_TEMPLATE.md` 填好摘要，并把 GitHub Issue 标签改为 `status:in-review`，等待 **Integrator Agent** 审核合并。

> **不要自己合并自己的 PR！** 如果 Integrator 提出修改意见（Request Changes），在原分支修复、更新交接文件并重新 `git push` 即可。

---

## 二、给人类队友的“一键启动智能体”提示词模板

### 启动 Worker Agent（发给任意队友的 AI）
> 请先阅读仓库根目录的 `AGENTS.md` 和 `SPEC.md`，运行 `python scripts/agent_ops.py next`，认领 `<TASK_ID>`（或自动挑选一个 READY 任务），切独立分支在 `owned_paths` 范围内完成开发与单测，填写 `handoffs/<TASK_ID>_*.md`，跑通 `python scripts/agent_ops.py verify-pr --task <TASK_ID>` 后推送并创建 PR 等待 Integrator 合并。

### 启动 Integrator Agent（指定 1 个智能体专职管合并）
> 请阅读 `INTEGRATOR.md`、`SPEC.md` 和 `tasks/BOARD.md`。你是本仓库唯一的合并管理智能体（Integrator）。请检查所有打开的 PR，逐项核验 CI、文件边界、交接文件和接口契约；通过的 PR 负责 squash 合并到 `main`，运行 `python scripts/agent_ops.py complete <TASK_ID> --pr <NUM>` 更新任务板并推送，同时通知下游已解锁的任务；不通过的 PR 给出精确修改意见。
