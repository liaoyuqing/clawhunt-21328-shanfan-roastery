import os
import time
import uuid
from .db import connect
from .errors import ApiError
from . import inventory, units
from .ledger import add_entry
from .timeutil import business_date, now_iso


def _roast_row(conn, roast_id: int):
    row = conn.execute("SELECT * FROM roasts WHERE id = ?", (roast_id,)).fetchone()
    if row is None:
        raise ApiError(404, "ROAST_NOT_FOUND", "烘焙批次不存在")
    return row


def roast_dict(conn, row) -> dict:
    green = conn.execute("SELECT bean FROM green_lots WHERE id = ?", (row["green_lot_id"],)).fetchone()
    lot = conn.execute("SELECT id FROM roasted_lots WHERE roast_id = ? ORDER BY id DESC LIMIT 1", (row["id"],)).fetchone()
    return {
        "id": row["id"], "code": row["code"], "greenLotId": row["green_lot_id"],
        "bean": green["bean"] if green else "",
        "plannedKg": row["planned_kg"], "plannedGrams": int(row["planned_grams"]),
        "greenInputKg": row["green_input_kg"], "greenInputGrams": row["green_input_grams"],
        "outputKg": row["output_kg"], "outputGrams": row["output_grams"],
        "status": row["status"], "note": row["note"],
        "createdAt": row["created_at"], "startedAt": row["started_at"],
        "completedAt": row["completed_at"], "completedBy": row["completed_by"],
        "commandId": row["command_id"], "version": int(row["version"]),
        "roastedLotId": lot["id"] if lot else None,
    }


def list_roasts(conn, status=None, q=None, green_lot_id=None, limit=50, offset=0) -> dict:
    clauses = []
    params = []
    if status is not None:
        clauses.append("r.status = ?")
        params.append(status)
    if q:
        clauses.append("(r.code LIKE ? OR g.bean LIKE ?)")
        like = "%" + q + "%"
        params.extend([like, like])
    if green_lot_id is not None:
        clauses.append("r.green_lot_id = ?")
        params.append(green_lot_id)
    clause = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    base = " FROM roasts r JOIN green_lots g ON g.id = r.green_lot_id"
    total = int(conn.execute("SELECT COUNT(*) AS c" + base + clause, params).fetchone()["c"])
    rows = conn.execute("SELECT r.*" + base + clause + " ORDER BY r.id LIMIT ? OFFSET ?", params + [int(limit), int(offset)]).fetchall()
    return {"items": [roast_dict(conn, r) for r in rows], "total": total, "limit": int(limit), "offset": int(offset)}


def get_roast_detail(conn, roast_id: int) -> dict:
    from . import ledger as ledger_service
    row = _roast_row(conn, roast_id)
    green = inventory.get_green_lot_row(conn, row["green_lot_id"])
    lot_row = conn.execute("SELECT * FROM roasted_lots WHERE roast_id = ? ORDER BY id DESC LIMIT 1", (roast_id,)).fetchone()
    entries = ledger_service.list_entries(conn, roast_id=roast_id, limit=200)
    return {
        "roast": roast_dict(conn, row),
        "greenLot": inventory.green_lot_dict(conn, green),
        "roastedLot": inventory.roasted_lot_dict(conn, lot_row) if lot_row else None,
        "ledger": entries["items"],
    }


def complete_roast(roast_id: int, payload) -> dict:
    conn = connect()
    try:
        row = _roast_row(conn, roast_id)
        green = inventory.get_green_lot_row(conn, row["green_lot_id"])
        time.sleep(0.02)
        input_kg = payload.greenInputKg if payload.greenInputKg is not None else row["planned_kg"]
        input_grams = units.kg_to_grams(input_kg)
        output_grams = units.kg_to_grams(payload.outputKg)
        now = now_iso()
        bdate = business_date(now)
        completed_by = payload.completedBy or "值班员"
        operation = "OP-" + uuid.uuid4().hex[:12]
        # write 1: roast state
        conn.execute(
            "UPDATE roasts SET status = 'COMPLETED', green_input_kg = ?, green_input_grams = ?, "
            "output_kg = ?, output_grams = ?, completed_at = ?, completed_by = ?, command_id = ?, "
            "version = version + 1 WHERE id = ?",
            (input_kg, input_grams, payload.outputKg, output_grams, now, completed_by, payload.commandId, roast_id),
        )
        # write 2: green deduction and new roasted lot
        conn.execute("UPDATE green_lots SET consumed_grams = consumed_grams + ? WHERE id = ?", (input_grams, row["green_lot_id"]))
        seq = int(conn.execute("SELECT COUNT(*) AS n FROM roasted_lots WHERE roast_id = ?", (roast_id,)).fetchone()["n"]) + 1
        lot_code = "RL-%04d-%d" % (roast_id, seq)
        cur = conn.execute(
            "INSERT INTO roasted_lots(code, roast_id, bean, grams_in, shipped_grams, adjust_grams, status, created_at) "
            "VALUES (?,?,?,?,0,0,'ACTIVE',?)",
            (lot_code, roast_id, green["bean"], output_grams, now),
        )
        lot_id = cur.lastrowid
        if os.environ.get("SHANFAN_FAULT") == "complete-ledger":
            raise RuntimeError("injected fault before ledger write")
        # write 3: ledger entries
        e1 = add_entry(conn, entry_type="ROAST_CONSUME", account="GREEN", qty_grams=-input_grams,
                       qty_kg=units.normalize_kg(input_kg), occurred_at=now, business_date=bdate,
                       green_lot_id=row["green_lot_id"], roast_id=roast_id, operation_id=operation, note="完工耗用生豆")
        e2 = add_entry(conn, entry_type="ROAST_OUTPUT", account="ROASTED", qty_grams=output_grams,
                       qty_kg=units.normalize_kg(payload.outputKg), occurred_at=now, business_date=bdate,
                       roasted_lot_id=lot_id, roast_id=roast_id, operation_id=operation, note="完工入账熟豆")
        lot_row = conn.execute("SELECT * FROM roasted_lots WHERE id = ?", (lot_id,)).fetchone()
        return {
            "roast": roast_dict(conn, _roast_row(conn, roast_id)),
            "roastedLot": inventory.roasted_lot_dict(conn, lot_row),
            "ledgerEntries": [e1, e2],
            "commandId": payload.commandId,
        }
    finally:
        conn.close()


def void_roast(roast_id: int, payload) -> dict:
    conn = connect()
    try:
        row = _roast_row(conn, roast_id)
        if row["status"] != "COMPLETED":
            raise ApiError(409, "INVALID_STATE", "只有已完成批次可以作废")
        lots = conn.execute("SELECT * FROM roasted_lots WHERE roast_id = ? AND status = 'ACTIVE' ORDER BY id", (roast_id,)).fetchall()
        for lot in lots:
            active = int(conn.execute("SELECT COUNT(*) AS c FROM reservations WHERE roasted_lot_id = ? AND status = 'ACTIVE'", (lot["id"],)).fetchone()["c"])
            if active:
                raise ApiError(409, "RESERVATIONS_ACTIVE", "该批次仍有有效预留，不能作废", roastedLotId=lot["id"], activeReservations=active)
        now = now_iso()
        bdate = business_date(now)
        input_grams = int(row["green_input_grams"] or 0)
        conn.execute("UPDATE roasts SET status = 'VOIDED', version = version + 1 WHERE id = ?", (roast_id,))
        conn.execute("UPDATE roasted_lots SET status = 'VOIDED' WHERE roast_id = ? AND status = 'ACTIVE'", (roast_id,))
        conn.execute("UPDATE green_lots SET consumed_grams = consumed_grams - ? WHERE id = ?", (input_grams, row["green_lot_id"]))
        entries = [add_entry(conn, entry_type="VOID_GREEN_RESTORE", account="GREEN", qty_grams=input_grams,
                             qty_kg=row["green_input_kg"], occurred_at=now, business_date=bdate,
                             green_lot_id=row["green_lot_id"], roast_id=roast_id, operation_id=payload.commandId, note="作废冲回生豆")]
        for lot in lots:
            entries.append(add_entry(conn, entry_type="VOID_ROAST_OUTPUT", account="ROASTED", qty_grams=-int(lot["grams_in"]),
                                     qty_kg=row["output_kg"], occurred_at=now, business_date=bdate,
                                     roasted_lot_id=lot["id"], roast_id=roast_id, operation_id=payload.commandId, note="作废冲回熟豆"))
        return {
            "roast": roast_dict(conn, _roast_row(conn, roast_id)),
            "ledgerEntries": entries,
            "commandId": payload.commandId,
        }
    finally:
        conn.close()


def reopen_roast(roast_id: int, payload) -> dict:
    conn = connect()
    try:
        row = _roast_row(conn, roast_id)
        if row["status"] != "VOIDED":
            raise ApiError(409, "INVALID_STATE", "只有已作废批次可以重开")
        conn.execute(
            "UPDATE roasts SET status = 'ROASTING', green_input_kg = NULL, green_input_grams = NULL, "
            "output_kg = NULL, output_grams = NULL, completed_at = NULL, completed_by = NULL, "
            "command_id = NULL, version = version + 1 WHERE id = ?",
            (roast_id,),
        )
        return {"roast": roast_dict(conn, _roast_row(conn, roast_id)), "commandId": payload.commandId}
    finally:
        conn.close()
