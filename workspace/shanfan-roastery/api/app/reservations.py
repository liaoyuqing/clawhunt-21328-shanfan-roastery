import time
import uuid
from .db import connect
from .errors import ApiError
from . import inventory
from .ledger import add_entry
from .timeutil import business_date, now_iso


def reservation_dict(row) -> dict:
    return {
        "id": row["id"], "orderNo": row["order_no"], "roastedLotId": row["roasted_lot_id"],
        "qtyGrams": int(row["qty_grams"]), "status": row["status"], "commandId": row["command_id"],
        "createdAt": row["created_at"], "cancelledAt": row["cancelled_at"],
    }


def _reservation_row(conn, reservation_id: int):
    row = conn.execute("SELECT * FROM reservations WHERE id = ?", (reservation_id,)).fetchone()
    if row is None:
        raise ApiError(404, "RESERVATION_NOT_FOUND", "预留记录不存在")
    return row


def list_reservations(conn, roasted_lot_id=None, status=None, order_no=None, limit=50, offset=0) -> dict:
    clauses = []
    params = []
    if roasted_lot_id is not None:
        clauses.append("roasted_lot_id = ?")
        params.append(roasted_lot_id)
    if status is not None:
        clauses.append("status = ?")
        params.append(status)
    if order_no is not None:
        clauses.append("order_no = ?")
        params.append(order_no)
    clause = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = int(conn.execute("SELECT COUNT(*) AS c FROM reservations" + clause, params).fetchone()["c"])
    rows = conn.execute("SELECT * FROM reservations" + clause + " ORDER BY id LIMIT ? OFFSET ?", params + [int(limit), int(offset)]).fetchall()
    return {"items": [reservation_dict(r) for r in rows], "total": total, "limit": int(limit), "offset": int(offset)}


def create_reservation(payload) -> dict:
    conn = connect()
    try:
        lot = conn.execute("SELECT * FROM roasted_lots WHERE id = ?", (payload.roastedLotId,)).fetchone()
        if lot is None:
            raise ApiError(404, "ROASTED_LOT_NOT_FOUND", "熟豆批不存在")
        if lot["status"] != "ACTIVE":
            raise ApiError(409, "INVALID_STATE", "该熟豆批已作废，不能预留")
        info = inventory.roasted_lot_dict(conn, lot)
        if int(payload.qtyGrams) > info["availableGrams"]:
            raise ApiError(409, "INSUFFICIENT_STOCK", "可预留量不足", availableGrams=info["availableGrams"])
        time.sleep(0.03)
        now = now_iso()
        bdate = business_date(now)
        command = (payload.commandId or "auto") + "-" + uuid.uuid4().hex[:8]
        cur = conn.execute(
            "INSERT INTO reservations(order_no, roasted_lot_id, qty_grams, status, command_id, created_at) VALUES (?,?,?, 'ACTIVE', ?, ?)",
            (payload.orderNo, payload.roastedLotId, int(payload.qtyGrams), command, now),
        )
        rid = cur.lastrowid
        add_entry(conn, entry_type="RESERVATION", account="ORDER", qty_grams=int(payload.qtyGrams),
                  occurred_at=now, business_date=bdate, reservation_id=rid, roasted_lot_id=payload.roastedLotId,
                  operation_id=command, note="订单预留")
        row = conn.execute("SELECT * FROM reservations WHERE id = ?", (rid,)).fetchone()
        lot_row = conn.execute("SELECT * FROM roasted_lots WHERE id = ?", (payload.roastedLotId,)).fetchone()
        return {
            "reservation": reservation_dict(row),
            "roastedLot": inventory.roasted_lot_dict(conn, lot_row),
            "commandId": payload.commandId,
        }
    finally:
        conn.close()


def cancel_reservation(reservation_id: int, payload) -> dict:
    conn = connect()
    try:
        row = _reservation_row(conn, reservation_id)
        if row["status"] != "ACTIVE":
            raise ApiError(409, "INVALID_STATE", "只有有效预留可以取消")
        now = now_iso()
        bdate = business_date(now)
        conn.execute("UPDATE reservations SET status = 'CANCELLED', cancelled_at = ? WHERE id = ?", (now, reservation_id))
        add_entry(conn, entry_type="RESERVATION_CANCEL", account="ORDER", qty_grams=-int(row["qty_grams"]),
                  occurred_at=now, business_date=bdate, reservation_id=reservation_id,
                  roasted_lot_id=row["roasted_lot_id"], operation_id=payload.commandId, note="取消预留")
        row = _reservation_row(conn, reservation_id)
        lot_row = conn.execute("SELECT * FROM roasted_lots WHERE id = ?", (row["roasted_lot_id"],)).fetchone()
        return {
            "reservation": reservation_dict(row),
            "roastedLot": inventory.roasted_lot_dict(conn, lot_row),
            "commandId": payload.commandId,
        }
    finally:
        conn.close()
