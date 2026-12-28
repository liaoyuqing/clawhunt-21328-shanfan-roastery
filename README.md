# 21328 · 山矾烘焙所 · FastAPI + React 缺陷修复题包

> 一题一件：原创虚构烘焙工坊的烘焙批次、库存总账与订单预留跨端缺陷修复。难度：困难。

本仓库是一道完整评测题：给出带缺陷的初始 workspace、详细契约与三轮工单、原创参考解、独立 verifier（HTTP 黑盒 + 真实浏览器）及来源授权与真实运行证据。**所有业务、品牌、数据、界面均为虚构原创**，不含真实生产数据、个人隐私或有效凭证。

## 目录结构

| 路径 | 内容 |
| --- | --- |
| task/brief.md | 任务说明（给解题者） |
| task/contract.md | 公开 HTTP 契约、错误码、环境变量、前端 data-testid 口径 |
| task/issues/ | 三轮原始反馈：r1 重复完工、r2 并发超预留、r3 克数与营业日 |
| workspace/shanfan-roastery/ | 带缺陷初始 workspace（FastAPI + Pydantic + SQLite；React + TypeScript + Vite；旧回归 tests/） |
| solution/README.md、solution/fix.patch、solution/shanfan-roastery/ | 参考修复树与补丁 |
| verifier/ | 独立验证器：run_all.py 编排、api_tests/ pytest 黑盒、ui/run_ui.mjs Playwright、check_package.py、check_uniqueness.py、states_probe.py |
| provenance/ | 来源、授权、逐文件台账、MIT / CC BY 4.0 / OFL 1.1 原文、第三方依赖清单 |
| verification/ | 两轮干净复跑的原始日志、截图、负向对照与验收矩阵 |
| docs/checks/ac-states.log | 固定字段 AC 状态日志（AC | state_item | expected | actual | evidence） |

## 环境与依赖

- Python 3.12、Node 22 LTS（含 npm）、git；SQLite 为文件库，无外部服务。
- 后端：FastAPI 0.115.6、Uvicorn 0.32.1、Pydantic 2.10.4、tzdata 2024.2、pytest 8.3.4、httpx 0.28.1。
- 前端：React 18.3.1、React Router 6.28.0、Vite 6.0.5、TypeScript 5.7.2、@fontsource/inter 5.1.0。
- verifier 浏览器：Playwright 1.66.0（优先使用本机缓存的 Chromium；不可用时回退到系统 Edge / Chrome 通道）。
- 安装阶段需要访问 npm / PyPI（或镜像）；运行与验证阶段不联网、不需要账号与密钥。

## 快速开始（干净副本）

后端：

```
cd solution/shanfan-roastery/api
python -m pip install -r requirements-dev.txt
python -m app.seed --reset
python -m uvicorn app.main:app --port 8000
```

前端：

```
cd ../web
npm ci
npm run typecheck
npm run build
npm run preview -- --port 4173
```

预览进程需把环境变量 `SHANFAN_API_ORIGIN` 设为后端源（协议 http、后端主机、端口 8000）；Vite 将 `/api` 代理到该源。旧回归：`python -m pytest tests -q`（在项目根执行，13 项）。

完整验证（会自动建 venv、安装依赖、构建、起服务、跑 pytest 与 Playwright）：

```
python verifier/run_all.py --target solution/shanfan-roastery --output verification/round2-proposal
```

对初始缺陷树做负向对照：把 `--target` 换成 `workspace/shanfan-roastery`，`--output` 换成 `verification/negative-workspace`（预期非 0 退出并列出失败项）。

## 参考解修复清单（与 solution/fix.patch 一致）

1. 整数克：`api/app/units.py` 改用 `Decimal` 精确换算并校验三位小数；非法返回 422。
2. 事务与状态机：`api/app/roasts.py` 以 `BEGIN IMMEDIATE` 包住完工/作废/重开，完工仅限 ROASTING、产出不高于投豆、生豆不为负、批次/生豆/熟豆/两笔流水同事务；`complete-ledger` 故障注入点位于写总账前。
3. 幂等命令：新增 `api/app/idempotency.py` 与 `commands` 表；所有写操作强制 `commandId`，同命令同体重放首次回执、同命令异体 409 `COMMAND_CONFLICT`，并发由写事务串行化。
4. 并发预留：`api/app/reservations.py` 在 `BEGIN IMMEDIATE` 内校验并占用可用量，不足 409 且无半条写入。
5. 营业日与回填：`api/app/timeutil.py` 以 Asia/Shanghai 计算 `business_date`；新增 `api/app/backfill.py`，启动自动回填 + `POST /api/v1/maintenance/backfill` 幂等重算历史克数/营业日及关联字段，不改完成时间。
6. 报表：`api/app/reports.py` 以上海自然日区间查询 UTC 时间戳并分组。
7. 前端：`web/src/cache.ts` 写后清空缓存；两个弹窗以 `useRef` 防重、按请求体缓存 `commandId` 并在重试时复用、失败保留弹窗并显示错误、成功后失效刷新；409 也触发可售量刷新。

## 验收标准映射（AC）

| AC | 要求 | 交付与证据 |
| --- | --- | --- |
| 1 | 任务说明、初始 workspace、参考解、verifier 齐全 | task/、workspace/、solution/、verifier/、provenance/、verification/；`verification/ac1-package.txt`、`verification/round2-proposal/ac1-package.txt` |
| 2 | 环境独立启动并稳定复现 | 干净克隆两轮安装/类型检查/构建/测试全部 EXIT=0；`verification/ac2-clean-run.txt`、`verification/round1-requirement/`、`verification/round2-proposal/`；种子两次 digest 相同 |
| 3 | verifier 覆盖功能与回归、正确性检查 | 独立 pytest 黑盒 + Playwright 五场景 + 故障注入/回填/并发/边界/5000 流水汇总；`verification/round2-proposal/pytest-api.log`、`ui-playwright.log`、`ui-shots/` |
| 4 | 不完整实现与规避测试不通过；不同正确实现均通过 | 初始 workspace 负向对照失败；两份只修一半的负向对照失败（见 `verification/negative-workspace/`、`verification/negative-partial-no-lock/` 预留模块回退为先查后插、`verification/negative-partial-float-units/` 克数换算回退为浮点截断）；verifier 只断言公开回执/错误/不变量/可见交互 |
| 5 | 附来源与授权说明 | provenance/README.md、files.csv、THIRD_PARTY.md、三份许可证原文；`verification/ac5-uniqueness.txt` |

## 已知边界

- Playwright 优先用本机已缓存的 Chromium；若缓存缺失且无系统 Edge/Chrome，需要先执行 `npx playwright install chromium`。
- 验证日志中的本机路径与回环地址已替换为 `<local-path>` / `<loopback>` / `<ip>` 令牌，其余输出原样保留。
- 题目面向本机单进程 SQLite；不涉及多实例、消息队列、真实支付或公网部署。
