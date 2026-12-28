def entry_dict(row) -> dict:
    return {
        "id": row["id"],
        "entryNo": row["entry_no"],
        "entryType": row["entry_type"],
        "account": row["account"],
        "greenLotId": row["green_lot_id"],
        "roastedLotId": row["roasted_lot_id"],
        "roastId": row["roast_id"],
        "reservationId": row["reservation_id"],
        "qtyKg": row["qty_kg"],
        "qtyGrams": int(row["qty_grams"]),
        "businessDate": row["business_date"],
        "occurredAt": row["occurred_at"],
        "operationId": row["operation_id"],
        "note": row["note"],
        "createdAt": row["created_at"],
    }


def next_entry_no(conn) -> str:
    row = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 AS n FROM ledger").fetchone()
    return "LE-%06d" % int(row["n"])


def add_entry(conn, *, entry_type, account, qty_grams, occurred_at, business_date, qty_kg=None,
              green_lot_id=None, roasted_lot_id=None, roast_id=None, reservation_id=None,
              operation_id=None, note="", entry_no=None, created_at=None) -> dict:
    if entry_no is None:
        entry_no = next_entry_no(conn)
    if created_at is None:
        created_at = occurred_at
    cur = conn.execute(
        "INSERT INTO ledger(entry_no, entry_type, account, green_lot_id, roasted_lot_id, roast_id, "
        "reservation_id, qty_kg, qty_grams, business_date, occurred_at, operation_id, note, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (entry_no, entry_type, account, green_lot_id, roasted_lot_id, roast_id, reservation_id,
         qty_kg, int(qty_grams), business_date, occurred_at, operation_id, note, created_at),
    )
    row = conn.execute("SELECT * FROM ledger WHERE id = ?", (cur.lastrowid,)).fetchone()
    return entry_dict(row)


def list_entries(conn, *, account=None, entry_type=None, business_date=None, date_from=None,
                 date_to=None, roast_id=None, green_lot_id=None, roasted_lot_id=None,
                 reservation_id=None, entry_no=None, limit=200, offset=0) -> dict:
    where = []
    params = []
    def add(clause, value):
        where.append(clause)
        params.append(value)
    if account is not None:
        add("account = ?", account)
    if entry_type is not None:
        add("entry_type = ?", entry_type)
    if business_date is not None:
        add("business_date = ?", business_date)
    if date_from is not None:
        add("business_date >= ?", date_from)
    if date_to is not None:
        add("business_date <= ?", date_to)
    if roast_id is not None:
        add("roast_id = ?", roast_id)
    if green_lot_id is not None:
        add("green_lot_id = ?", green_lot_id)
    if roasted_lot_id is not None:
        add("roasted_lot_id = ?", roasted_lot_id)
    if reservation_id is not None:
        add("reservation_id = ?", reservation_id)
    if entry_no is not None:
        add("entry_no = ?", entry_no)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    total = int(conn.execute("SELECT COUNT(*) AS c FROM ledger" + clause, params).fetchone()["c"])
    rows = conn.execute("SELECT * FROM ledger" + clause + " ORDER BY id LIMIT ? OFFSET ?", params + [int(limit), int(offset)]).fetchall()
    return {"items": [entry_dict(r) for r in rows], "total": total, "limit": int(limit), "offset": int(offset)}


def summary(conn, account=None) -> dict:
    clause = ""
    params = []
    if account is not None:
        clause = " WHERE account = ?"
        params = [account]
    row = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(qty_grams), 0) AS s FROM ledger" + clause, params).fetchone()
    by_account = {r["account"]: int(r["s"]) for r in conn.execute(
        "SELECT account, COALESCE(SUM(qty_grams), 0) AS s FROM ledger" + clause + " GROUP BY account ORDER BY account", params)}
    by_type = {r["entry_type"]: {"count": int(r["c"]), "totalGrams": int(r["s"])} for r in conn.execute(
        "SELECT entry_type, COUNT(*) AS c, COALESCE(SUM(qty_grams), 0) AS s FROM ledger" + clause + " GROUP BY entry_type ORDER BY entry_type", params)}
    return {"count": int(row["c"]), "totalGrams": int(row["s"]), "byAccount": by_account, "byType": by_type}
