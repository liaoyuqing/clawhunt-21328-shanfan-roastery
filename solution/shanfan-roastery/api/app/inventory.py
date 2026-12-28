from .errors import ApiError


def green_lot_dict(conn, row) -> dict:
    available = int(row["received_grams"]) + int(row["adjust_grams"]) - int(row["consumed_grams"])
    return {
        "id": row["id"], "code": row["code"], "bean": row["bean"], "process": row["process"],
        "receivedKg": row["received_kg"], "receivedGrams": int(row["received_grams"]),
        "consumedGrams": int(row["consumed_grams"]), "adjustGrams": int(row["adjust_grams"]),
        "availableGrams": available, "receivedAt": row["received_at"], "createdAt": row["created_at"],
    }


def get_green_lot_row(conn, lot_id: int):
    row = conn.execute("SELECT * FROM green_lots WHERE id = ?", (lot_id,)).fetchone()
    if row is None:
        raise ApiError(404, "GREEN_LOT_NOT_FOUND", "生豆批不存在")
    return row


def list_green_lots(conn, q=None, limit=50, offset=0) -> dict:
    where = ""
    params = []
    if q:
        where = " WHERE code LIKE ? OR bean LIKE ? OR process LIKE ?"
        like = "%" + q + "%"
        params = [like, like, like]
    total = int(conn.execute("SELECT COUNT(*) AS c FROM green_lots" + where, params).fetchone()["c"])
    rows = conn.execute("SELECT * FROM green_lots" + where + " ORDER BY id LIMIT ? OFFSET ?", params + [int(limit), int(offset)]).fetchall()
    return {"items": [green_lot_dict(conn, r) for r in rows], "total": total, "limit": int(limit), "offset": int(offset)}


def roasted_reserved(conn, lot_id: int) -> int:
    row = conn.execute("SELECT COALESCE(SUM(qty_grams), 0) AS s FROM reservations WHERE roasted_lot_id = ? AND status = 'ACTIVE'", (lot_id,)).fetchone()
    return int(row["s"])


def roasted_lot_dict(conn, row) -> dict:
    on_hand = int(row["grams_in"]) + int(row["adjust_grams"]) - int(row["shipped_grams"])
    if row["status"] == "VOIDED":
        reserved = 0
        available = 0
    else:
        reserved = roasted_reserved(conn, row["id"])
        available = on_hand - reserved
    return {
        "id": row["id"], "code": row["code"], "roastId": row["roast_id"], "bean": row["bean"],
        "gramsIn": int(row["grams_in"]), "shippedGrams": int(row["shipped_grams"]),
        "adjustGrams": int(row["adjust_grams"]), "reservedGrams": reserved,
        "availableGrams": available, "status": row["status"], "createdAt": row["created_at"],
    }


def get_roasted_lot_row(conn, lot_id: int):
    row = conn.execute("SELECT * FROM roasted_lots WHERE id = ?", (lot_id,)).fetchone()
    if row is None:
        raise ApiError(404, "ROASTED_LOT_NOT_FOUND", "熟豆批不存在")
    return row


def list_roasted_lots(conn, status=None, q=None, roast_id=None, limit=50, offset=0) -> dict:
    clauses = []
    params = []
    if status is not None:
        clauses.append("status = ?")
        params.append(status)
    if q:
        clauses.append("(code LIKE ? OR bean LIKE ?)")
        like = "%" + q + "%"
        params.extend([like, like])
    if roast_id is not None:
        clauses.append("roast_id = ?")
        params.append(roast_id)
    clause = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = int(conn.execute("SELECT COUNT(*) AS c FROM roasted_lots" + clause, params).fetchone()["c"])
    rows = conn.execute("SELECT * FROM roasted_lots" + clause + " ORDER BY id LIMIT ? OFFSET ?", params + [int(limit), int(offset)]).fetchall()
    return {"items": [roasted_lot_dict(conn, r) for r in rows], "total": total, "limit": int(limit), "offset": int(offset)}


def get_green_lot_detail(conn, lot_id: int) -> dict:
    from . import ledger as ledger_service
    row = get_green_lot_row(conn, lot_id)
    entries = ledger_service.list_entries(conn, green_lot_id=lot_id, limit=500)
    return {"greenLot": green_lot_dict(conn, row), "ledger": entries["items"]}


def get_roasted_lot_detail(conn, lot_id: int) -> dict:
    from . import ledger as ledger_service
    from .reservations import reservation_dict
    row = get_roasted_lot_row(conn, lot_id)
    res_rows = conn.execute("SELECT * FROM reservations WHERE roasted_lot_id = ? ORDER BY id", (lot_id,)).fetchall()
    entries = ledger_service.list_entries(conn, roasted_lot_id=lot_id, limit=500)
    return {
        "roastedLot": roasted_lot_dict(conn, row),
        "reservations": [reservation_dict(r) for r in res_rows],
        "ledger": entries["items"],
    }