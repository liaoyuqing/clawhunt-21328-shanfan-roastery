from . import units
from .db import connect
from .timeutil import business_date


def _exact_signed(kg: str, old_grams: int) -> int:
    exact = units.kg_to_grams(kg)
    return exact if int(old_grams) >= 0 else -exact


def run(conn) -> dict:
    counts = {"ledgerGrams": 0, "ledgerDates": 0, "greenLots": 0, "roasts": 0, "roastedLots": 0}
    for row in conn.execute("SELECT id, qty_kg, qty_grams, occurred_at, business_date FROM ledger").fetchall():
        new_grams = int(row["qty_grams"])
        if row["qty_kg"] is not None:
            new_grams = _exact_signed(row["qty_kg"], row["qty_grams"])
        new_date = business_date(row["occurred_at"])
        if new_grams != int(row["qty_grams"]):
            conn.execute("UPDATE ledger SET qty_grams = ? WHERE id = ?", (new_grams, row["id"]))
            counts["ledgerGrams"] += 1
        if new_date != row["business_date"]:
            conn.execute("UPDATE ledger SET business_date = ? WHERE id = ?", (new_date, row["id"]))
            counts["ledgerDates"] += 1
    for row in conn.execute("SELECT id, received_kg, received_grams FROM green_lots").fetchall():
        new_grams = units.kg_to_grams(row["received_kg"])
        if new_grams != int(row["received_grams"]):
            conn.execute("UPDATE green_lots SET received_grams = ? WHERE id = ?", (new_grams, row["id"]))
            counts["greenLots"] += 1
    for row in conn.execute("SELECT id, planned_kg, planned_grams, green_input_kg, green_input_grams, output_kg, output_grams FROM roasts").fetchall():
        planned = units.kg_to_grams(row["planned_kg"])
        input_grams = units.kg_to_grams(row["green_input_kg"]) if row["green_input_kg"] is not None else None
        output_grams = units.kg_to_grams(row["output_kg"]) if row["output_kg"] is not None else None
        old_input = int(row["green_input_grams"]) if row["green_input_grams"] is not None else None
        old_output = int(row["output_grams"]) if row["output_grams"] is not None else None
        if planned != int(row["planned_grams"]) or input_grams != old_input or output_grams != old_output:
            conn.execute("UPDATE roasts SET planned_grams = ?, green_input_grams = ?, output_grams = ? WHERE id = ?", (planned, input_grams, output_grams, row["id"]))
            counts["roasts"] += 1
    for row in conn.execute("SELECT id, consumed_grams FROM green_lots").fetchall():
        total = conn.execute("SELECT COALESCE(SUM(qty_grams), 0) AS s FROM ledger WHERE account = 'GREEN' AND green_lot_id = ? AND entry_type IN ('ROAST_CONSUME', 'VOID_GREEN_RESTORE')", (row["id"],)).fetchone()["s"]
        new_consumed = -int(total)
        if new_consumed != int(row["consumed_grams"]):
            conn.execute("UPDATE green_lots SET consumed_grams = ? WHERE id = ?", (new_consumed, row["id"]))
            counts["greenLots"] += 1
    for row in conn.execute("SELECT l.id AS id, l.grams_in AS grams_in, r.output_grams AS output_grams FROM roasted_lots l JOIN roasts r ON r.id = l.roast_id").fetchall():
        if row["output_grams"] is not None and int(row["output_grams"]) != int(row["grams_in"]):
            conn.execute("UPDATE roasted_lots SET grams_in = ? WHERE id = ?", (int(row["output_grams"]), row["id"]))
            counts["roastedLots"] += 1
    return {"updated": sum(counts.values()), "counts": counts}


def run_standalone() -> dict:
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            result = run(conn)
            conn.execute("COMMIT")
        except BaseException:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        return result
    finally:
        conn.close()
