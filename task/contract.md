# 公开契约（修复目标）

本文件是验收的唯一口径。错误响应统一为 `{"detail": {"code": "...", "message": "...", ...}}`（Pydantic 字段校验失败的默认 422 除外）；下文的错误码均指 `detail.code`。金额单位不使用；重量单位为整数克。

## 1. 时间与营业日

- 所有持久化时间使用 UTC ISO 文本 `YYYY-MM-DDTHH:MM:SSZ`。
- 营业日 = 时间点在 `Asia/Shanghai` 时区的自然日，区间为 `[当日 00:00, 次日 00:00)`。
- 环境变量 `SHANFAN_NOW`（可选，UTC ISO 秒）用于测试固定当前时间；未设置时取系统时钟。
- 回填接口 `POST /api/v1/maintenance/backfill`（无请求体）：幂等重算所有 `ledger` 行 `qty_kg → qty_grams`、`business_date`，以及 `green_lots.received_grams/consumed_grams`、`roasts.planned_grams/green_input_grams/output_grams`、`roasted_lots.grams_in`；不得修改任何 `completed_at`。返回 `{"updated": <变更行数>, "counts": {...}}`，第二次调用 `updated` 必须为 0。修复版 API 启动时自动执行一次（环境变量 `SHANFAN_BACKFILL=off` 可关闭自动执行，仅用于验证回填接口本身）。

## 2. 重量

- 千克文本最多三位小数且必须为正数；非法输入返回 422 `INVALID_KG`。
- 千克 → 克使用十进制精确换算（例如 `0.290` → 290），不得经二进制浮点。
- 记账、库存、预留、汇总、回填全部使用整数克。

## 3. 状态机与完工

- `POST /api/v1/roasts/{id}/complete`，请求体：`{commandId, outputKg, greenInputKg?, completedBy?}`。
  - 仅 `ROASTING` 可完工，否则 409 `INVALID_STATE`；批次不存在 404 `ROAST_NOT_FOUND`。
  - `greenInputKg` 缺省取批次 `planned_kg`；`outputKg > greenInputKg` 返回 422 `OUTPUT_EXCEEDS_INPUT`；输入或产出非正/非法返回 422。
  - 投豆量超过生豆批可用量返回 409 `INSUFFICIENT_GREEN`，且不得产生任何写入。
  - 成功时同事务完成：批次置 `COMPLETED` 并写入投入/产出/完成时间/操作人/命令号；生豆批 `consumed_grams` 增加；新建 `ACTIVE` 熟豆批（`grams_in` = 产出克数）；写入 `ROAST_CONSUME`（account=GREEN，负克数）与 `ROAST_OUTPUT`（account=ROASTED，正克数）两笔流水。任一写入失败全部回滚。
  - 返回 `{roast, roastedLot, ledgerEntries, commandId}`；同命令同体重放必须返回与首次完全相同的 JSON 与状态码，且不新增熟豆批或流水。
  - `SHANFAN_FAULT=complete-ledger` 时在写总账之前抛出异常（HTTP 500），供 verifier 验证回滚。
- `POST /api/v1/roasts/{id}/void`，请求体 `{commandId, reason?}`：仅 `COMPLETED` 可作废，否则 409 `INVALID_STATE`；若其任何 `ACTIVE` 熟豆批仍有 `ACTIVE` 预留，返回 409 `RESERVATIONS_ACTIVE`；成功时批次与熟豆批置 `VOIDED`、恢复生豆 `consumed_grams`、写入 `VOID_GREEN_RESTORE`(+投入) 与 `VOID_ROAST_OUTPUT`(−产出) 流水。返回 `{roast, ledgerEntries, commandId}`。
- `POST /api/v1/roasts/{id}/reopen`，请求体 `{commandId}`：仅 `VOIDED` 可重开，否则 409 `INVALID_STATE`；成功时置 `ROASTING` 并清空完工字段，旧熟豆批保持 `VOIDED`；之后可再次完工生成新的熟豆批。返回 `{roast, commandId}`。

## 4. 预留与取消

- `POST /api/v1/reservations`，请求体 `{commandId, roastedLotId, qtyGrams, orderNo}`：
  - 熟豆批不存在 404 `ROASTED_LOT_NOT_FOUND`；非 `ACTIVE` 返回 409 `INVALID_STATE`；
  - 在单个写事务内校验 `qtyGrams <= 可售量`（可售量 = `grams_in + adjust_grams − shipped_grams − 有效预留合计`），不足返回 409 `INSUFFICIENT_STOCK` 且不得留下预留或流水；
  - 成功写入 `ACTIVE` 预留与 `RESERVATION`（account=ORDER，正克数）流水，返回 `{reservation, roastedLot, commandId}`；同命令同体重放返回首次回执；同命令异体 409 `COMMAND_CONFLICT`。
- `POST /api/v1/reservations/{id}/cancel`，请求体 `{commandId}`：仅 `ACTIVE` 可取消，否则 409 `INVALID_STATE`；成功置 `CANCELLED` 并写 `RESERVATION_CANCEL`（account=ORDER，负克数）流水；同命令同体重放返回首次回执。
- 任何写操作缺少 `commandId`（或为空串）返回 422。

## 5. 库存与盘点

- 生豆批：`availableGrams = received_grams + adjust_grams − consumed_grams`，不得为负。
- 熟豆批：`status=VOIDED` 时 `availableGrams=0`、`reservedGrams=0`；`ACTIVE` 时 `reservedGrams` 为有效预留合计、`availableGrams = grams_in + adjust_grams − shipped_grams − reservedGrams`，不得为负。
- `POST /api/v1/inventory/counts`，请求体 `{commandId, scope: GREEN|ROASTED, targetId, countedGrams, note?, countedBy?}`：
  - GREEN：`deltaGrams = countedGrams − 当前可用量`，累加到 `adjust_grams`；ROASTED：`countedGrams` 为账面总库存（含预留），低于有效预留返回 409 `COUNT_BELOW_RESERVED`，`deltaGrams = countedGrams − (grams_in + adjust_grams − shipped_grams)`，累加到 `adjust_grams`；
  - 写一条 `COUNT_ADJUST` 流水（account 为 GREEN 或 ROASTED，`qty_grams=deltaGrams`）与盘点记录，返回 `{count, ledgerEntry, greenLot|roastedLot, commandId}`；同命令同体重放返回首次回执。

## 6. 查询接口（只读）

- `GET /health` → `{"status": "ok"}`。
- `GET /api/v1/green-lots?q=&limit=&offset=` 与 `GET /api/v1/green-lots/{id}` → `{greenLot, ledger}`；列表返回 `{items, total, limit, offset}`。
- `GET /api/v1/roasts?status=&q=&greenLotId=&limit=&offset=`；`GET /api/v1/roasts/{id}` → `{roast, greenLot, roastedLot, ledger}`，`roastedLot` 取该批次最新一条熟豆批（无则 null）。
- `GET /api/v1/roasted-lots?status=&q=&roastId=&limit=&offset=`；`GET /api/v1/roasted-lots/{id}` → `{roastedLot, reservations, ledger}`。
- `GET /api/v1/reservations?roastedLotId=&status=&orderNo=&limit=&offset=`。
- `GET /api/v1/ledger?account=&entryType=&businessDate=&dateFrom=&dateTo=&roastId=&greenLotId=&roastedLotId=&reservationId=&entryNo=&limit=&offset=`，`limit` 上限 10000；`GET /api/v1/ledger/summary?account=` → `{count, totalGrams, byAccount, byType}`，全部由整数汇总。
- `GET /api/v1/inventory/counts?scope=&targetId=&limit=&offset=`。
- `GET /api/v1/reports/daily?date=YYYY-MM-DD` 或 `?month=YYYY-MM` → `{date, month, days, totals}`；每天字段：`date, completedCount, greenInputGrams, outputGrams, yieldPercent(两位小数字符串), reservedCount, reservedGrams`；按 `completed_at` / `reserved created_at` 的上海营业日归属，只统计 `COMPLETED` 批次与仍 `ACTIVE` 的预留；`month` 返回当月每一天。总账流水字段：`id, code` 之外的 `entryNo, entryType, account, greenLotId, roastedLotId, roastId, reservationId, qtyKg, qtyGrams, businessDate, occurredAt, operationId, note, createdAt`；批次字段：`id, code, greenLotId, bean, plannedKg, plannedGrams, greenInputKg, greenInputGrams, outputKg, outputGrams, status, note, createdAt, startedAt, completedAt, completedBy, commandId, version, roastedLotId`；熟豆批字段：`id, code, roastId, bean, gramsIn, shippedGrams, adjustGrams, reservedGrams, availableGrams, status, createdAt`；预留字段：`id, orderNo, roastedLotId, qtyGrams, status, commandId, createdAt, cancelledAt`。

## 7. 前端（web/）

路由：`/roasts`、`/roasts/:id`、`/roasted`、`/roasted/:id`、`/reports?month=YYYY-MM`（缺省 `2026-06`）。以下 `data-testid` 必须存在且文本口径一致：
- 烘焙列表：`roast-row-<id>`、`roast-status-<id>`（英文状态原值）、`open-complete-<id>`（仅 ROASTING 显示）、`roast-link-<id>`；完工弹窗：`complete-dialog`、`complete-output-kg`、`complete-by`、`complete-confirm`、`complete-cancel`、`complete-error`。
- 熟豆列表：`roasted-row-<id>`、`roasted-available-<id>`（文本 `<克数> g`）、`roasted-link-<id>`、`open-reserve-<id>`；详情：`detail-available`（`<克数> g`）、`detail-reserved`、`open-reserve-detail`；预留弹窗：`reserve-dialog`、`reserve-available`（`<克数> g`）、`reserve-order`、`reserve-qty`、`reserve-confirm`、`reserve-cancel`、`reserve-error`。
- 日报：`report-month`、`report-total-completed`、`report-total-input`、`report-total-output`、`report-row-<YYYY-MM-DD>`、`report-count-<日期>`、`report-input-<日期>`、`report-output-<日期>`。
- 提交时使用稳定 `commandId`：同一次弹窗会话中请求体不变则重试复用同一 `commandId`，请求体变化后重新生成；提交期间按钮禁用且用同步标志阻止重复提交；失败时弹窗保持打开并显示 `*_error`（含错误码），不得按成功关闭；成功或收到 409 后使读写缓存失效，重新从接口拉取，使列表、详情、预留弹窗和日报显示权威值。
- 页面不得依赖浏览器本地时区做营业日换算（营业日只由后端返回）。

## 8. verifier 使用的环境变量

| 变量 | 作用 |
| --- | --- |
| SHANFAN_DB | SQLite 文件路径（缺省 `data/shanfan.db`，相对项目根） |
| SHANFAN_NOW | 固定当前 UTC 时间，格式 `YYYY-MM-DDTHH:MM:SSZ` |
| SHANFAN_FAULT | 仅支持值 `complete-ledger`：完工在写总账前抛错 |
| SHANFAN_BACKFILL | 设为 `off` 关闭启动自动回填 |
| SHANFAN_API_ORIGIN | 前端构建/预览时 Vite 代理指向的 API 源 |