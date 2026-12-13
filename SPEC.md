# SPEC.md — 接口契约（Single Source of Truth）

本文件锁死全组共享的数据结构、标签顺序、文件路径和评测口径。**任何人在未提 PR 经全组同意前，不得私自更改已锁定字段名或顺序。**

---

## 1. 联合隐状态定义（Canonical Order）

所有参考后验 `q_ref`、模型预测 `probs`、统计汇总必须严格遵循以下 **固定 4 维顺序**：

| 索引 | 编码 | 含义 |
| :---: | :---: | :--- |
| `0` | `AL` | 偏好重箱 A，徒手力量低（Low） |
| `1` | `AH` | 偏好重箱 A，徒手力量高（High） |
| `2` | `BL` | 偏好轻箱 B，徒手力量低（Low） |
| `3` | `BH` | 偏好轻箱 B，徒手力量高（High） |

- 提示词中的选项顺序 `option_order` 必须随机打乱（`["AL", "AH", "BL", "BH"]` 的排列）。
- **强制还原**：计算损失或保存预测前，必须使用 `woc.schema.unshuffle_probs()` 将 4 个选项的 logits/概率还原为上述标准顺序。

---

## 2. 场景族划分与防泄露规则

- **按场景族（`family_id`）整体划分**：同一布局及其旋转、镜像、交换箱位等价布局必须归入同一 `family_id`，严禁跨 split 出现。
- **试跑与正式隔离**：100 个试跑族（`split="pilot"`）与正式数据集完全不相交。
- **Preliminary 正式规模**：400 个场景族按 `60% / 10% / 30%` 划分为 `train=240`、`val=40`、`test=120`。
- **文本防泄露**：输入给模型的 `text` 字段只能包含房间初始可见描述和**截至当前步 `step` 已发生的观测与已知干预**，严禁包含真实偏好、真实力量、未来动作或尚未发生的递车时点。

---

## 3. 前缀样本格式（`data/<version>/<split>_<condition>.jsonl`）

每行一条 JSON，必须通过 `woc.schema.validate_prefix_sample()` 校验：

```json
{
  "sample_id": "fam0042_AL_delayed_t2",
  "family_id": 42,
  "split": "train",
  "condition": "IS",
  "cart_timing": "delayed",
  "step": 2,
  "true_state": "AL",
  "option_order": ["BL", "AL", "BH", "AH"],
  "text": "Room description ... Event prefix up to step 2 ... Options (A/B/C/D): ...",
  "q_ref": [0.42, 0.08, 0.31, 0.19],
  "meta": {
    "dist_to_a": 4,
    "dist_to_b": 2,
    "diagnostic_al_near_b": true
  }
}
```

字段约束：
- `split` ∈ `{"pilot", "train", "val", "test", "ood_terrain", "ood_rewrite"}`
- `condition` ∈ `{"IS", "RS", "IH", "RH", "MS", "eval"}`
- `cart_timing` ∈ `{"none", "start", "delayed"}`
- `step` ∈ `{1, 2, 3}`
- `q_ref`：长度 4，所有元素 $\ge 0$，且 $\left|\sum q - 1\right| < 10^{-5}$。

---

## 4. 模型预测格式（`runs/<exp_id>/preds_<split>.jsonl`）

无论是零样本（`direct` / `multi`）还是 LoRA 微调组（`IS` / `RS` / `IH` / `RH` / `MS`），预测文件统一输出为每行一条 JSON，通过 `woc.schema.validate_prediction_record()` 校验：

```json
{
  "sample_id": "fam0042_AL_delayed_t2",
  "family_id": 42,
  "cart_timing": "delayed",
  "step": 2,
  "probs": [0.39, 0.11, 0.33, 0.17]
}
```

- `probs` 必须已经是**标准顺序 `["AL", "AH", "BL", "BH"]`** 且归一化求和为 1。
- 闭环评测（Q3）直接读取 `preds_test.jsonl`，同一房间/隐状态的 `none` 与 `delayed` 分支共享前两步随机数流与输入，避免闭环中重复在线调用大模型。

---

## 5. 五组训练条件与等预算约束

| 组别 | 数据来源 | 监督目标 |
| :---: | :--- | :--- |
| `IS` | 干预均衡场景族（覆盖 4 状态 × 3 推车时点） | 软标签 `q_ref`（交叉熵） |
| `RS` | 随机轨迹（无车 75% / 开局有车 12.5% / 延迟递车 12.5%） | 软标签 `q_ref` |
| `IH` | 复用 `IS` 输入与排序 | 硬标签 `true_state`（one-hot） |
| `RH` | 复用 `RS` 输入与排序 | 硬标签 `true_state`（one-hot） |
| `MS` | 6 倍随机池按 `(true_state, step, 熵区间)` 无放回难度匹配 | 软标签 `q_ref` |

- **等 token 预算**：所有微调组按完整样本截取至统一 token 预算上限，实际消耗 token 数距上限误差应 `< 300` tokens，并如实写入 `record.json`。

---

## 6. Q3 闭环助手代价与评分口径

- 动作空间：`wait`、`ask`（全局限 1 次，回答以 90% 概率反映真实首选，按已知似然更新后验）、`offer_cart`、`help_A`、`help_B`。
- 默认代价参数（可在 `configs/controller_v1.yaml` 中做敏感度扫描）：
  - `ask`: `0.04`
  - `offer_cart`: `0.10`
  - `help_A` / `help_B`: `0.18`
  - 助手帮搬错箱额外扣分：`0.25`
  - `net_utility = 1(拿到首选箱) - total_cost`
- 必含参照策略：`always_offer`、`ask_first`、`goal_only`（固定能力先验）、`oracle_ref`（精确后验驱动同一控制器）。

---

## 7. 实验结果归档（`results/<exp_id>/record.json`）

每次正式训练或评测结束，必须通过 `woc.tracking.save_run_record()` 在 `results/<exp_id>/record.json` 写入溯源记录（提交进 Git）。缺失 `git_commit` 或 `data_version` 的结果不得用于最终论文表格。
