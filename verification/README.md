# 验证证据索引

所有日志由 `verifier/run_all.py` 在干净克隆中真实执行产生；日志内的本机路径与回环地址统一替换为 `<local-path>` / `<loopback>` / `<ip>` 令牌，其余原样保留。

| 路径 | 内容 |
| --- | --- |
| `verification/ac1-package.txt` | AC1 包完整性检查输出（与 round2 内同名文件一致） |
| `verification/ac2-clean-run.txt` | 两轮干净环境的 venv、pip、npm ci、typecheck、build、seed 确定性输出与退出码 |
| `verification/ac5-uniqueness.txt` | 指纹零重叠、关键词零命中、许可证原文与 files.csv 覆盖检查 |
| `verification/round1-requirement/` | 第 1 轮（按需求 AC 逐条）：完整 verifier 输出、pytest、Playwright、截图、回填/故障/原子性检查、states 日志 |
| `verification/round2-proposal/` | 第 2 轮（按提案承诺复核）：在全新克隆重复第 1 轮全部步骤 |
| `verification/negative-workspace/` | 负向对照：对初始带缺陷 workspace 跑完整 verifier，记录全部失败项 |
| `verification/negative-partial-no-lock/` | 负向对照：残缺实现（仅把预留模块回退为无锁的先查后插，其余为修复版），verifier 判否 |
| `verification/negative-partial-float-units/` | 负向对照：残缺实现（仅把克数单位模块回退为浮点截断，其余为修复版），verifier 判否 |
| `docs/checks/ac-states.log` | 对运行中的修复版 API 采集的固定字段状态日志（与 round2 一致） |

每个轮次目录内：`summary.txt`（检查项与结果）、`commands.log`（命令与退出码）、`ac2-clean-run.txt`、`pytest-api.log`、`ui-playwright.log`、`ui-shots/`（5 张真实浏览器截图与 `ui-results.json`）、`backfill-check.txt`、`fault-check.txt`、`ac-states.log`、`ac1-package.txt`、`ac5-uniqueness.txt`。
