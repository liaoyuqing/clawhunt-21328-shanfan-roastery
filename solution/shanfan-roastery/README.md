# 山矾烘焙所 · 生产总账系统（FastAPI + React）

虚构精品咖啡烘焙工坊的内部生产台账：生豆批、烘焙批次、熟豆批、订单预留、总账流水、手工盘点与营业日报。

## 目录

| 路径 | 说明 |
| --- | --- |
| api/app/ | FastAPI 应用：路由在 main.py，事务与业务在 roasts / reservations / counts / reports / inventory / ledger / seed 模块 |
| api/app/migrations.py | 内嵌 SQL 迁移与 schema_migrations 版本表 |
| api/app/seed.py | 固定种子 21328 的合成数据与历史导入 |
| data/legacy_import.json | 旧版导入的历史错值夹具（0.870 kg 记 869 g、UTC 营业日） |
| web/ | React 18 + TypeScript + Vite 前端（烘焙批次、熟豆库存、日报） |
| tests/ | 项目自带旧回归（作废/重开、盘点、筛选、报表、预留取消） |

## 环境变量

| 变量 | 缺省 | 说明 |
| --- | --- | --- |
| SHANFAN_DB | data/shanfan.db | SQLite 文件路径（相对进程工作目录或绝对路径） |
| SHANFAN_NOW | 空 | 固定当前 UTC 时间 `YYYY-MM-DDTHH:MM:SSZ`，用于确定性测试 |
| SHANFAN_FAULT | 空 | 仅 `complete-ledger`：完工在写总账前抛错，供事务回滚验证 |
| SHANFAN_BACKFILL | 空 | 参考修复版支持 `off` 关闭启动自动回填 |
| SHANFAN_API_ORIGIN | 空 | Vite 开发/预览代理的 API 源（协议 + 主机 + 端口） |

## 启动

后端（在 `api/` 目录执行，保证 `app` 可导入）：

```
python -m pip install -r requirements-dev.txt
python -m app.seed --reset
python -m uvicorn app.main:app --port 8000
```

前端（在 `web/` 目录执行）：

```
npm ci
npm run typecheck
npm run build
npm run preview -- --port 4173
```

预览进程需要设置 `SHANFAN_API_ORIGIN` 指向后端源（协议为 http、主机为运行后端的机器、端口 8000），Vite 会把 `/api` 代理到该源；浏览器只访问前端同源地址。

## 测试

```
python -m pytest tests -q
```

13 项旧回归覆盖：作废/重开/再次完工、有效预留阻止作废、手工盘点（生豆/熟豆）、预留创建/取消、筛选分页、详情、月报/日报、总账筛选与汇总。

## 关键业务口径

- 就是整数克：`available = grams_in + adjust_grams − shipped_grams − 有效预留合计`；生豆 `available = received_grams + adjust_grams − consumed_grams`。
- 营业日按 Asia/Shanghai 切分；总账流水记录 `qty_kg` 原文与整数 `qty_grams`。
- 预留只针对 `ACTIVE` 熟豆批；`VOIDED` 熟豆批不可预留，接口返回的可用量为 0。
- 批次状态：`ROASTING → COMPLETED → VOIDED → ROASTING`（重开后旧熟豆批保持 VOIDED）。
- 种子数据：40 个生豆批、120 个合成烘焙批次（75 完成 / 20 烘焙中 / 25 已作废）、120 个订单预留（90 有效 / 30 已取消）、2 个边界批次、3 条历史导入记录（3 个生豆批、1 个历史批次、1 个历史熟豆批、1 个历史预留），以及 2500 对历史取消流水。
