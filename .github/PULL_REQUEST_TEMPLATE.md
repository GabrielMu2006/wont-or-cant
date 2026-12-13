## Claim & Track
- **Track**: Track `<1~5>`
- **Claim Issue**: Closes #

## What Changed & Why (正交改进说明)
- 改动文件：
- 核心思路：

## Validation (`val`) Evidence
| Metric | Before (`main`) | After (this PR) |
| :--- | :---: | :---: |
| Joint Error `D` (↓) | | |
| Closed-loop `net_utility` (↑) | | |

## Checklist
- [ ] 仅改动本 Track 对应的正交文件，未破坏 `SPEC.md`
- [ ] 本地 `pytest -v` 全部通过，未提交权重/原始数据
- [ ] 仅在 `val` 集调优，未在 `test` 集刷分
