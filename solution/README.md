# 参考解说明（solution/）

`solution/shanfan-roastery/` 是可运行的完整修复树；`solution/fix.patch` 是从初始 workspace 到修复树的统一补丁（路径相对 `shanfan-roastery/` 项目根，可在 workspace 副本根执行 `git apply`）。

## 修复文件清单（相对项目根）

| 文件 | 变更 |
| --- | --- |
| api/app/units.py | 浮点截断 → Decimal 精确换算、三位小数与正数校验、规范化文本 |
| api/app/timeutil.py | `business_date` 改为 Asia/Shanghai；新增日/月 UTC 边界函数 |
| api/app/idempotency.py | 新增：命令表读写、请求体规范化哈希、同体重放/异体 409 |
| api/app/backfill.py | 新增：幂等回填历史克数、营业日与关联实体字段 |
| api/app/roasts.py | 完工/作废/重开改为写事务 + 幂等 + 状态机 + 库存校验 + 故障注入点 |
| api/app/reservations.py | 预留/取消改为 `BEGIN IMMEDIATE` 事务 + 幂等 + 原子校验 |
| api/app/counts.py | 盘点改为写事务 + 幂等；熟豆盘点以总库存为口径 |
| api/app/reports.py | 以 UTC 区间查询后按上海营业日分组，Decimal 计算出成率 |
| api/app/schemas.py | 所有写请求强制非空 `commandId` |
| api/app/main.py | 启动自动回填（`SHANFAN_BACKFILL=off` 可关）；新增 `POST /api/v1/maintenance/backfill` |
| web/src/cache.ts | 写成功后清空读缓存并通知订阅者重拉 |
| web/src/components/CompleteRoastDialog.tsx | 同步防重、按请求体复用 commandId、失败保留弹窗与错误、成功失效刷新 |
| web/src/components/ReserveDialog.tsx | 同上；409 时也失效刷新可售量 |

其余文件（inventory、ledger、migrations、seed、data/legacy_import.json、tests、前端页面与样式）与初始 workspace 相同；`seed.py` 通过 `units` 与 `timeutil` 的修复自动获得正确新数据，历史导入夹具保持错值以验证回填。

## 运行

```
cd solution/shanfan-roastery/api
python -m pip install -r requirements-dev.txt
python -m app.seed --reset
python -m uvicorn app.main:app --port 8000
```

启动日志级别为 warning 时不打印访问地址；API 源用 http 协议 + 本机主机 + 8000 端口表示。前端在 `../web`：`npm ci && npm run build`，设置 `SHANFAN_API_ORIGIN` 后 `npm run preview -- --port 4173`。

## 补丁应用

在 `workspace/shanfan-roastery` 的副本根目录：`git apply --check ../fix.patch` 通过后 `git apply ../fix.patch`，即可得到与 `solution/shanfan-roastery` 等价的树。补丁由逐文件 diff 生成，应用校验记录在验证日志中。

## 修复后仍保留的旧能力

- 作废：仍只允许 `COMPLETED`、仍受有效预留阻塞，重开后旧熟豆批保持 `VOIDED`，可再次完工生成新熟豆批；
- 手工盘点：生豆调整可用量、熟豆以总库存为口径且不得低于有效预留；
- 预留取消：恢复可售量并写反向流水；
- 筛选、分页、详情字段与前端 data-testid 全部保留。
