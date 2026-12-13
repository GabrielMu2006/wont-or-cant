# Handoff: <TASK_ID> — <任务简短标题>

- **Task ID**: `<TASK_ID>`
- **Agent / Author**: `<agent-id>`
- **Branch**: `agent/<agent-id>/<TASK_ID>`
- **Status**: `ready_for_review`

## 1. Summary of Changes
简要说明完成了什么功能，列清新增/修改的核心文件：
- `path/to/file1.py`: ...
- `path/to/file2.py`: ...

## 2. Interface & Contract for Downstream Agents
下游智能体可以直接调用的入口、CLI 命令、函数签名或输出文件路径：
```bash
# 示例命令
```
- 确认已遵守 `SPEC.md` 规范（标准顺序 `AL/AH/BL/BH`、无隐藏信息泄露、配置驱动）：`YES`

## 3. Verification Evidence
贴出实际运行过的测试/自检命令与关键输出（禁止编造）：
```text
$ pytest -v
...
```

## 4. Known Limitations / Risks / Next Steps
- 已知限制或待优化参数：
- 建议下游 `<NEXT_TASK_ID>` 注意的事项：
