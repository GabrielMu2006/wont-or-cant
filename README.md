# Won't or Can't?

**Won't or Can't? Learning to Separate Goals from Capabilities with Executable Interventions**

5 人课程项目协作仓库（本地开发 + 按小时租用云端 GPU 方案）。

---

## 1. 仓库结构

```text
wont-or-cant/
├── SPEC.md                   # 接口契约（唯一事实源，所有人与 AI 必须遵守）
├── AGENTS.md                 # AI 编程助手统一规范
├── pyproject.toml            # Python 3.12 依赖（区分 cpu / gpu / dev）
├── configs/                  # 实验超参配置（YAML），严禁在代码里硬编码超参
│   ├── sim_v1.yaml
│   ├── train_base.yaml
│   └── controller_v1.yaml
├── src/woc/                  # 主代码包
│   ├── schema.py             # 数据结构校验 & 选项顺序还原工具
│   ├── tracking.py           # 实验自动溯源（生成 record.json + 可选 SwanLab/W&B）
│   ├── sim/                  # [同学1] 模拟器、规划器、场景族与 OOD 数据生成
│   ├── controller/           # [同学2] 精确后验核验、Q1 零样本、Q3 闭环控制器与基线
│   ├── modeling/             # [同学3/4] Qwen3-4B LoRA 训练与推理管线
│   └── eval/                 # [同学5] 统计指标、配对 Bootstrap、误差分析与可视化
├── scripts/
│   ├── cloud_setup.sh        # 云端 GPU（如 AutoDL 4090）一键初始化脚本
│   └── sync_artifacts.py     # 数据版本与 LoRA adapter 同步脚本（HF / ModelScope）
├── tests/                    # PR 自动触发的轻量单测（纯 CPU）
├── data/                     # 本地数据目录（内容已 .gitignore，不入库）
├── checkpoints/              # 本地 LoRA 权重目录（内容已 .gitignore，不入库）
└── results/                  # 轻量结果归档（record.json / summary.csv / paired.csv，入库）
```

---

## 2. 快速开始

### 本地开发机（纯 CPU / 4060 笔记本，0 租卡成本）

```bash
git clone <your-github-repo-url>
cd wont-or-cant

python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -e ".[cpu,dev]"
pytest -v
```

### 云端 GPU 租卡（推荐单张 RTX 4090 24GB，用完即关机）

```bash
git clone <your-github-repo-url>
cd wont-or-cant

# 1. 一键安装 GPU 环境并（可选）拉取 Qwen3-4B-Instruct-2507
bash scripts/cloud_setup.sh --download-model

# 2. 拉取定版数据集（需先在环境变量或命令行指定私有同步库）
python scripts/sync_artifacts.py pull-data --version data-v1 --repo <org/wont-or-cant-artifacts>

# 3. 跑完实验后：推送 LoRA adapter（供队友跑 OOD/闭环），并提交轻量 results/ 回 GitHub
python scripts/sync_artifacts.py push-adapter --name is_s17 --repo <org/wont-or-cant-artifacts>
git add results/ configs/
git commit -m "exp: add is_s17 results"
git push
```

> **省钱铁律**：先在本地跑通 `pytest` 和极小样本自检，再开云卡；实验跑完同步好 `results/` 和 adapter 后**立刻关机释放**。

---

## 3. 五人并行分工（按耗时均衡）

| 成员 | 负责目录 | 核心任务 |
| :--- | :--- | :--- |
| **同学 1** | `src/woc/sim/`, `configs/sim_*.yaml` | 模拟器校准、精确后验计算、400 族防泄露数据生成、`MS` 难度匹配与 OOD 数据集 |
| **同学 2** | `src/woc/controller/`, `configs/controller_*.yaml` | Q1 零样本提示探索、Q3 代价敏感闭环控制器、4 个策略基线与成本敏感度实验 |
| **同学 3** | `src/woc/modeling/`, `configs/train_*.yaml` | LoRA 训练与测速定标、`IS` / `IH` 训练调优、多种子复验与 OOD 推理 |
| **同学 4** | `src/woc/modeling/`, `configs/train_*.yaml` | `RS` / `RH` / `MS` 对照组并行训练、预算缩放曲线、多种子复验与 OOD 推理 |
| **同学 5** | `src/woc/eval/`, `results/` | 统一评测、按族 5,000 次配对 Bootstrap、失败案例误差分析与交互式 HTML Demo |

> 论文（Overleaf NeurIPS 模板）与课堂 PPT 在实验结果锁定后，由 5 人按上述模块并行撰写。

---

## 4. GitHub 协作规范

1. **分支流**：`main` 开启保护，禁止直接 push。每人开短分支（如 `feat/sim-calib`、`exp/lora-is`），跑过 `pytest` 后提 PR 合并。
2. **数据版本锁定**：每次正式数据定版打 Git Tag（如 `data-v1-prelim`），同时通过 `sync_artifacts.py` 上传对应版本。
3. **实验追踪**：
   - 使用 GitHub Issues（已内置实验模板）记录假设、超参改动与误差分析结论；
   - 训练/评测脚本统一调用 `src/woc/tracking.py` 生成 `results/<exp_id>/record.json`（自动绑定 `git_commit`、`data_version` 和 SwanLab/W&B 链接）。
4. **严禁大文件入库**：模型权重（`*.safetensors`）、原始数据（`data/`）和逐条大预测文件不要提交进 Git。
