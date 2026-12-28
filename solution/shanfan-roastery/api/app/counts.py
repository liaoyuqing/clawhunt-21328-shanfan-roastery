from . import idempotency, inventory
from .db import connect
from .errors import ApiError
from .ledger import add_entry
from .timeutil import business_date, now_iso


def _rollback(conn) -> None:
    try:
        conn.execute("ROLLBACK")
    except Exception:
        pass


def count_dict(row) -> dict:
    return {
        "id": row["id"], "scope": row["scope"], "targetId": row["target_id"],
        "countedGrams": int(row["counted_grams"]), "deltaGrams": int(row["delta_grams"]),
        "note": row["note"], "countedBy": row["counted_by"], "countedAt": row["counted_at"],
        "businessDate": row["business_date"], "commandId": row["command_id"],
    }


def list_counts(conn, scope=None, target_id=None, limit=50, offset=0) -> dict:
    clauses = []
    params = []
    if scope is not None:
        clauses.append("scope = ?")
        params.append(scope)
    if target_id is not None:
        clauses.append("target_id = ?")
        params.append(target_id)
    clause = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = int(conn.execute("SELECT COUNT(*) AS c FROM inventory_counts" + clause, params).fetchone()["c"])
    rows = conn.execute("SELECT * FROM inventory_counts" + clause + " ORDER BY id LIMIT ? OFFSET ?", params + [int(limit), int(offset)]).fetchall()
    return {"items": [count_dict(r) for r in rows], "total": total, "limit": int(limit), "offset": int(offset)}


def create_count(payload) -> dict:
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            body = {"scope": payload.scope, "targetId": int(payload.targetId), "countedGrams": int(payload.countedGrams),
                    "note": payload.note or "", "countedBy": payload.countedBy or "盘点员"}
            receipt = idempotency.lookup(conn, payload.commandId, "POST /api/v1/inventory/counts", body)
            if receipt is not None:
                conn.execute("COMMIT")
                return receipt
            now = now_iso()
            bdate = business_date(now)
            counted_by = payload.countedBy or "盘点员"
            note = payload.note or ""
            if payload.scope == "GREEN":
                row = inventory.get_green_lot_row(conn, payload.targetId)
                info = inventory.green_lot_dict(conn, row)
                delta = int(payload.countedGrams) - info["availableGrams"]
                conn.execute("UPDATE green_lots SET adjust_grams = adjust_grams + ? WHERE id = ?", (delta, payload.targetId))
                entry = add_entry(conn, entry_type="COUNT_ADJUST", account="GREEN", qty_grams=delta,
                                  occurred_at=now, business_date=bdate, green_lot_id=payload.targetId,
                                  operation_id=payload.commandId, note="盘点调整：" + note)
            else:
                row = inventory.get_roasted_lot_row(conn, payload.targetId)
                info = inventory.roasted_lot_dict(conn, row)
                if int(payload.countedGrams) < info["reservedGrams"]:
                    raise ApiError(409, "COUNT_BELOW_RESERVED", "盘点数低于有效预定量", reservedGrams=info["reservedGrams"])
                on_hand = info["gramsIn"] + info["adjustGrams"] - info["shippedGrams"]
                delta = int(payload.countedGrams) - on_hand
                conn.execute("UPDATE roasted_lots SET adjust_grams = adjust_grams + ? WHERE id = ?", (delta, payload.targetId))
                entry = add_entry(conn, entry_type="COUNT_ADJUST", account="ROASTED", qty_grams=delta,
                                  occurred_at=now, business_date=bdate, roasted_lot_id=payload.targetId,
                                  operation_id=payload.commandId, note="盘点调整：" + note)
            cur = conn.execute(
                "INSERT INTO inventory_counts(scope, target_id, counted_grams, delta_grams, note, counted_by, counted_at, business_date, command_id) VALUES (?,?,?,?,?,?,?,?,?)",
                (payload.scope, int(payload.targetId), int(payload.countedGrams), delta, note, counted_by, now, bdate, payload.commandId),
            )
            crow = conn.execute("SELECT * FROM inventory_counts WHERE id = ?", (cur.lastrowid,)).fetchone()
            result = {"count": count_dict(crow), "ledgerEntry": entry, "commandId": payload.commandId}
            if payload.scope == "GREEN":
                result["greenLot"] = inventory.green_lot_dict(conn, inventory.get_green_lot_row(conn, payload.targetId))
            else:
                result["roastedLot"] = inventory.roasted_lot_dict(conn, inventory.get_roasted_lot_row(conn, payload.targetId))
            idempotency.save(conn, payload.commandId, "POST /api/v1/inventory/counts", body, 200, result)
            conn.execute("COMMIT")
            return result
        except BaseException:
            _rollback(conn)
            raise
    finally:
        conn.close()
