## Task & Handoff
- **Task ID**: `Txx`
- **Issue**: Closes #
- **Handoff File**: `handoffs/Txx_<slug>.md`

## Checklist (Worker Agent 必填)
- [ ] 所有改动均位于 `tasks/tasks.json` 声明的 `owned_paths` 范围内，未修改 `SPEC.md` / `tasks/BOARD.md`
- [ ] 已创建并完整填写 `handoffs/Txx_<slug>.md`
- [ ] 已本地运行 `python scripts/agent_ops.py verify-pr --task Txx` 并全部 PASS
- [ ] 确认未提交权重、原始数据或 >5MB 大文件
- [ ] 严格遵守 `SPEC.md`（标准顺序 `AL/AH/BL/BH`、无信息泄露、`unshuffle_probs`）

## Summary & Verification Snippet
<!-- 粘贴交接文件中的核心验证输出 -->
