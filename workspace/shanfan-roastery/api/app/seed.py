import argparse
import hashlib
import json
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import migrations, units
from .config import DATA_DIR, db_file
from .db import connect
from .ledger import add_entry
from .timeutil import business_date

BEANS = ["夜航拼配", "雾岭水洗", "赤岩蜜处理", "白檀日晒", "青岚厌氧", "松脂深烘", "霜降微批", "溪石慢干"]
PROCESSES = ["水洗", "日晒", "蜜处理", "厌氧日晒"]
RECEIVE_KGS = ["5.750", "8.300", "12.500"]
ROAST_KGS = ["0.570", "0.580", "0.870", "1.150", "1.550", "2.300"]
ROASTING_KGS = ["0.290", "0.570", "0.580"]
RESERVATION_TIMES = [(1, 15), (3, 40), (7, 20), (9, 5), (11, 30), (13, 45), (16, 20), (18, 10), (21, 55)]


def _utc_text(day: datetime, hour: int, minute: int) -> str:
    return day.strftime("%Y-%m-%d") + "T%02d:%02d:00Z" % (hour, minute)


def _insert_roasted_lot(conn, roast_id: int, roast: str, bean: str, grams_in: int, status: str, created_at: str) -> int:
    seq = int(conn.execute("SELECT COUNT(*) AS n FROM roasted_lots WHERE roast_id = ?", (roast_id,)).fetchone()["n"]) + 1
    code = "RL-%04d-%d" % (roast_id, seq)
    cur = conn.execute(
        "INSERT INTO roasted_lots(code, roast_id, bean, grams_in, shipped_grams, adjust_grams, status, created_at) VALUES (?,?,?,?,0,0,?,?)",
        (code, roast_id, bean, grams_in, status, created_at),
    )
    return int(cur.lastrowid)


def _populate(conn, bulk_pairs: int) -> dict:
    rng = random.Random(21328)
    stats = {"greenLots": 0, "roasts": 0, "roastedLots": 0, "reservations": 0, "bulkPairs": 0}
    green_ids = []
    green_avail = {}
    for i in range(1, 41):
        kg = RECEIVE_KGS[rng.randrange(len(RECEIVE_KGS))]
        grams = units.kg_to_grams(kg)
        received_at = "2026-01-%02dT%02d:%02d:00Z" % (5 + (i % 16), 1 + (i % 7), (i * 7) % 60)
        bean = BEANS[(i - 1) % len(BEANS)]
        process = PROCESSES[(i - 1) % len(PROCESSES)]
        cur = conn.execute(
            "INSERT INTO green_lots(code, bean, process, received_kg, received_grams, consumed_grams, adjust_grams, received_at, created_at) VALUES (?,?,?,?,?,0,0,?,?)",
            ("GL-%04d" % i, bean, process, kg, grams, received_at, received_at),
        )
        gid = int(cur.lastrowid)
        green_ids.append(gid)
        green_avail[gid] = grams
        add_entry(conn, entry_type="GREEN_RECEIPT", account="GREEN", qty_grams=grams, qty_kg=kg,
                  occurred_at=received_at, business_date=business_date(received_at), green_lot_id=gid,
                  operation_id="SEED-GL-%04d" % i, note="期初入库")
    stats["greenLots"] += 40

    completed_lots = []
    base_day = datetime(2026, 3, 5, tzinfo=timezone.utc)
    for i in range(1, 121):
        gid = green_ids[(i - 1) % 40]
        bean = BEANS[(i - 1) % len(BEANS)]
        if i <= 75:
            status = "COMPLETED"
        elif i <= 95:
            status = "ROASTING"
        else:
            status = "VOIDED"
        if status == "COMPLETED":
            planned_kg = ROAST_KGS[(i - 1) % len(ROAST_KGS)]
            if units.kg_to_grams(planned_kg) > green_avail[gid]:
                smaller = [k for k in ROAST_KGS if units.kg_to_grams(k) <= green_avail[gid]]
                planned_kg = smaller[rng.randrange(len(smaller))] if smaller else ROASTING_KGS[0]
        elif status == "VOIDED":
            smaller = [k for k in ROAST_KGS if units.kg_to_grams(k) <= green_avail[gid]]
            planned_kg = smaller[rng.randrange(len(smaller))] if smaller else ROASTING_KGS[0]
        else:
            planned_kg = ROASTING_KGS[(i - 1) % len(ROASTING_KGS)]
        planned_grams = units.kg_to_grams(planned_kg)
        started_at = "2026-02-25T23:00:00Z"
        if status == "ROASTING":
            start_day = base_day + timedelta(days=(i * 5) % 60)
            started_at = _utc_text(start_day, 1 + (i % 6), (i * 9) % 60)
            conn.execute(
                "INSERT INTO roasts(code, green_lot_id, planned_kg, planned_grams, status, note, created_at, started_at, version) VALUES (?,?,?,?,?,?,?,?,0)",
                ("R-%04d" % i, gid, planned_kg, planned_grams, status, "合成批次", started_at, started_at),
            )
            stats["roasts"] += 1
            continue
        comp_day = base_day + timedelta(days=(i * 3) % 82)
        completed_at = _utc_text(comp_day, [2, 6, 9, 13, 16][i % 5], (i * 11) % 60)
        ratio = 0.74 + ((i % 7) * 0.01)
        raw_out = int(planned_grams * ratio)
        if raw_out <= 0:
            raw_out = max(1, planned_grams // 2)
        output_kg = units.grams_to_kg(raw_out)
        output_grams = units.kg_to_grams(output_kg)
        cur = conn.execute(
            "INSERT INTO roasts(code, green_lot_id, planned_kg, planned_grams, green_input_kg, green_input_grams, output_kg, output_grams, status, note, created_at, started_at, completed_at, completed_by, command_id, version) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
            ("R-%04d" % i, gid, planned_kg, planned_grams, planned_kg, planned_grams, output_kg, output_grams,
             status, "合成批次", started_at, started_at, completed_at, "周师傅", "seed-cmd-%04d" % i),
        )
        rid = int(cur.lastrowid)
        stats["roasts"] += 1
        green_avail[gid] -= planned_grams
        conn.execute("UPDATE green_lots SET consumed_grams = consumed_grams + ? WHERE id = ?", (planned_grams, gid))
        lot_status = "ACTIVE" if status == "COMPLETED" else "VOIDED"
        lot_id = _insert_roasted_lot(conn, rid, "R-%04d" % i, bean, output_grams, lot_status, completed_at)
        stats["roastedLots"] += 1
        bdate = business_date(completed_at)
        add_entry(conn, entry_type="ROAST_CONSUME", account="GREEN", qty_grams=-planned_grams, qty_kg=planned_kg,
                  occurred_at=completed_at, business_date=bdate, green_lot_id=gid, roast_id=rid,
                  operation_id="seed-cmd-%04d" % i, note="合成批次完工")
        add_entry(conn, entry_type="ROAST_OUTPUT", account="ROASTED", qty_grams=output_grams, qty_kg=output_kg,
                  occurred_at=completed_at, business_date=bdate, roasted_lot_id=lot_id, roast_id=rid,
                  operation_id="seed-cmd-%04d" % i, note="合成批次完工")
        if status == "VOIDED":
            green_avail[gid] += planned_grams
            conn.execute("UPDATE green_lots SET consumed_grams = consumed_grams - ? WHERE id = ?", (planned_grams, gid))
            add_entry(conn, entry_type="VOID_GREEN_RESTORE", account="GREEN", qty_grams=planned_grams, qty_kg=planned_kg,
                      occurred_at=completed_at, business_date=bdate, green_lot_id=gid, roast_id=rid,
                      operation_id="seed-void-%04d" % i, note="合成批次作废冲回")
            add_entry(conn, entry_type="VOID_ROAST_OUTPUT", account="ROASTED", qty_grams=-output_grams, qty_kg=output_kg,
                      occurred_at=completed_at, business_date=bdate, roasted_lot_id=lot_id, roast_id=rid,
                      operation_id="seed-void-%04d" % i, note="合成批次作废冲回")
        else:
            completed_lots.append((lot_id, output_grams))

    # 边界批次：上海 2026-02-28 23:59 与 2026-03-01 00:00
    boundary = [
        ("R-BND-2359", "GL-BND-2359", "0.700", "0.455", "2026-02-28T15:59:00Z", "边界水洗"),
        ("R-BND-0000", "GL-BND-0000", "0.600", "0.390", "2026-02-28T16:00:00Z", "边界日晒"),
    ]
    for r_code, g_code, plan_kg, out_kg, comp_at, bean in boundary:
        plan_g = units.kg_to_grams(plan_kg)
        out_g = units.kg_to_grams(out_kg)
        cur = conn.execute(
            "INSERT INTO green_lots(code, bean, process, received_kg, received_grams, consumed_grams, adjust_grams, received_at, created_at) VALUES (?,?,?,?,?,?,0,?,?)",
            (g_code, bean, "水洗", plan_kg, plan_g, plan_g, "2026-02-20T02:00:00Z", "2026-02-20T02:00:00Z"),
        )
        gid = int(cur.lastrowid)
        stats["greenLots"] += 1
        cur = conn.execute(
            "INSERT INTO roasts(code, green_lot_id, planned_kg, planned_grams, green_input_kg, green_input_grams, output_kg, output_grams, status, note, created_at, started_at, completed_at, completed_by, command_id, version) "
            "VALUES (?,?,?,?,?,?,?,?,'COMPLETED','边界批次',?,?,?,?,?,0)",
            (r_code, gid, plan_kg, plan_g, plan_kg, plan_g, out_kg, out_g, comp_at, comp_at, comp_at, "边界员", "seed-" + r_code),
        )
        rid = int(cur.lastrowid)
        stats["roasts"] += 1
        lot_id = _insert_roasted_lot(conn, rid, r_code, bean, out_g, "ACTIVE", comp_at)
        stats["roastedLots"] += 1
        bdate = business_date(comp_at)
        add_entry(conn, entry_type="GREEN_RECEIPT", account="GREEN", qty_grams=plan_g, qty_kg=plan_kg,
                  occurred_at="2026-02-20T02:00:00Z", business_date=business_date("2026-02-20T02:00:00Z"), green_lot_id=gid,
                  operation_id="SEED-" + g_code, note="边界批次入库")
        add_entry(conn, entry_type="ROAST_CONSUME", account="GREEN", qty_grams=-plan_g, qty_kg=plan_kg,
                  occurred_at=comp_at, business_date=bdate, green_lot_id=gid, roast_id=rid,
                  operation_id="SEED-" + r_code, note="边界批次完工")
        add_entry(conn, entry_type="ROAST_OUTPUT", account="ROASTED", qty_grams=out_g, qty_kg=out_kg,
                  occurred_at=comp_at, business_date=bdate, roasted_lot_id=lot_id, roast_id=rid,
                  operation_id="SEED-" + r_code, note="边界批次完工")

    # 120 个订单预留：90 个有效、30 个已取消
    for i in range(1, 121):
        if i <= 90:
            lot_id, _avail = completed_lots[(i - 1) % 45]
            qty = 150 if i % 2 == 1 else 100
            res_status = "ACTIVE"
        else:
            lot_id, _avail = completed_lots[45 + ((i - 91) % 30)]
            qty = 200
            res_status = "CANCELLED"
        day = datetime(2026, 3, 10, tzinfo=timezone.utc) + timedelta(days=(i * 3) % 78)
        hour, minute = RESERVATION_TIMES[i % len(RESERVATION_TIMES)]
        created_at = _utc_text(day, hour, minute)
        order_no = "SO-2026-%04d" % i
        command = "seed-so-%04d" % i
        cur = conn.execute(
            "INSERT INTO reservations(order_no, roasted_lot_id, qty_grams, status, command_id, created_at, cancelled_at) VALUES (?,?,?,?,?,?,?)",
            (order_no, lot_id, qty, res_status, command, created_at,
             (created_at if res_status == "ACTIVE" else _utc_text(day + timedelta(hours=1), hour, minute))),
        )
        rid = int(cur.lastrowid)
        stats["reservations"] += 1
        add_entry(conn, entry_type="RESERVATION", account="ORDER", qty_grams=qty, occurred_at=created_at,
                  business_date=business_date(created_at), reservation_id=rid, roasted_lot_id=lot_id,
                  operation_id=command, note="订单预留")
        if res_status == "CANCELLED":
            cancel_at = _utc_text(day + timedelta(hours=1), hour, minute)
            add_entry(conn, entry_type="RESERVATION_CANCEL", account="ORDER", qty_grams=-qty, occurred_at=cancel_at,
                      business_date=business_date(cancel_at), reservation_id=rid, roasted_lot_id=lot_id,
                      operation_id=command + "-cancel", note="取消预留")

    # 历史已取消预留流水，用于 5000 条以上的汇总回归
    for i in range(1, bulk_pairs + 1):
        qty = 100 + (i % 9) * 50
        day = datetime(2025, 11, 1, tzinfo=timezone.utc) + timedelta(days=(i - 1) % 28)
        occurred = _utc_text(day, i % 9, (i * 7) % 60)
        add_entry(conn, entry_type="RESERVATION", account="ORDER", qty_grams=qty, occurred_at=occurred,
                  business_date=business_date(occurred), operation_id="BULK-%04d" % i, note="历史取消单")
        add_entry(conn, entry_type="RESERVATION_CANCEL", account="ORDER", qty_grams=-qty, occurred_at=occurred,
                  business_date=business_date(occurred), operation_id="BULK-%04d" % i, note="历史取消单")
        stats["bulkPairs"] += 1

    # 历史导入：旧账数据保留导入时的错值，由修复版的回填纠正
    data = json.loads(Path(DATA_DIR, "legacy_import.json").read_text(encoding="utf-8"))
    green_map = {}
    for gl in data["greenLots"]:
        cur = conn.execute(
            "INSERT INTO green_lots(code, bean, process, received_kg, received_grams, consumed_grams, adjust_grams, received_at, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (gl["code"], gl["bean"], gl["process"], gl["receivedKg"], gl["receivedGrams"], gl["consumedGrams"], gl["adjustGrams"], gl["receivedAt"], gl["receivedAt"]),
        )
        green_map[gl["code"]] = int(cur.lastrowid)
        stats["greenLots"] += 1
    roast_map = {}
    for r in data["roasts"]:
        cur = conn.execute(
            "INSERT INTO roasts(code, green_lot_id, planned_kg, planned_grams, green_input_kg, green_input_grams, output_kg, output_grams, status, note, created_at, started_at, completed_at, completed_by, command_id, version) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
            (r["code"], green_map[r["greenLotCode"]], r["plannedKg"], r["plannedGrams"], r.get("greenInputKg"), r.get("greenInputGrams"),
             r.get("outputKg"), r.get("outputGrams"), r["status"], "历史导入", r.get("startedAt", r["completedAt"]),
             r.get("startedAt", r["completedAt"]), r.get("completedAt"), r.get("completedBy", "旧账导入"), r.get("commandId")),
        )
        roast_map[r["code"]] = int(cur.lastrowid)
        stats["roasts"] += 1
    lot_map = {}
    for l in data["roastedLots"]:
        cur = conn.execute(
            "INSERT INTO roasted_lots(code, roast_id, bean, grams_in, shipped_grams, adjust_grams, status, created_at) VALUES (?,?,?,?,0,0,?,?)",
            (l["code"], roast_map[l["roastCode"]], l["bean"], l["gramsIn"], l["status"], l["createdAt"]),
        )
        lot_map[l["code"]] = int(cur.lastrowid)
        stats["roastedLots"] += 1
    res_map = {}
    for r in data["reservations"]:
        cur = conn.execute(
            "INSERT INTO reservations(order_no, roasted_lot_id, qty_grams, status, command_id, created_at) VALUES (?,?,?,?,?,?)",
            (r["orderNo"], lot_map[r["roastedLotCode"]], r["qtyGrams"], r["status"], r["commandId"], r["createdAt"]),
        )
        res_map[r["orderNo"]] = int(cur.lastrowid)
        stats["reservations"] += 1
    for e in data["ledger"]:
        add_entry(conn, entry_no=e["entryNo"], entry_type=e["entryType"], account=e["account"], qty_grams=e["qtyGrams"],
                  qty_kg=e.get("qtyKg"), occurred_at=e["occurredAt"], business_date=e["businessDate"],
                  green_lot_id=green_map.get(e.get("greenLot")), roasted_lot_id=lot_map.get(e.get("roastedLot")),
                  roast_id=roast_map.get(e.get("roast")), reservation_id=res_map.get(e.get("orderNo")),
                  operation_id=e.get("operationId"), note=e.get("note", ""), created_at=e["occurredAt"])
    return stats


def _digest(conn) -> str:
    tables = ["green_lots", "roasts", "roasted_lots", "reservations", "ledger", "inventory_counts"]
    payload = {}
    for table in tables:
        payload[table] = [dict(r) for r in conn.execute("SELECT * FROM " + table + " ORDER BY id")]
    payload["commands"] = [dict(r) for r in conn.execute("SELECT * FROM commands ORDER BY command_id")]
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def run(reset: bool, bulk_pairs: int) -> dict:
    path = db_file()
    if reset:
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(path) + suffix)
            if candidate.exists():
                candidate.unlink()
    elif path.exists() and path.stat().st_size > 0:
        print("数据库已存在；请加 --reset 重建", file=sys.stderr)
        sys.exit(2)
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        migrations.apply_migrations(conn)
        conn.execute("BEGIN")
        try:
            stats = _populate(conn, bulk_pairs)
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        stats["ledgerEntries"] = int(conn.execute("SELECT COUNT(*) AS c FROM ledger").fetchone()["c"])
        stats["digest"] = _digest(conn)
        return stats
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="山矾烘焙所确定性种子数据")
    parser.add_argument("--reset", action="store_true", help="删除现有数据库后重建")
    parser.add_argument("--bulk-ledger", type=int, default=2500, help="历史已取消预留流水对数")
    args = parser.parse_args()
    stats = run(args.reset, args.bulk_ledger)
    print(json.dumps(stats, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
