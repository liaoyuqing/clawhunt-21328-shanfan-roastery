from .db import connect

SCHEMA_SQL = """
CREATE TABLE green_lots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  bean TEXT NOT NULL,
  process TEXT NOT NULL,
  received_kg TEXT NOT NULL,
  received_grams INTEGER NOT NULL,
  consumed_grams INTEGER NOT NULL DEFAULT 0,
  adjust_grams INTEGER NOT NULL DEFAULT 0,
  received_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE roasts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  green_lot_id INTEGER NOT NULL REFERENCES green_lots(id),
  planned_kg TEXT NOT NULL,
  planned_grams INTEGER NOT NULL,
  green_input_kg TEXT,
  green_input_grams INTEGER,
  output_kg TEXT,
  output_grams INTEGER,
  status TEXT NOT NULL DEFAULT 'ROASTING' CHECK (status IN ('ROASTING', 'COMPLETED', 'VOIDED')),
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  started_at TEXT NOT NULL,
  completed_at TEXT,
  completed_by TEXT,
  command_id TEXT,
  version INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE roasted_lots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  roast_id INTEGER NOT NULL REFERENCES roasts(id),
  bean TEXT NOT NULL,
  grams_in INTEGER NOT NULL,
  shipped_grams INTEGER NOT NULL DEFAULT 0,
  adjust_grams INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'VOIDED')),
  created_at TEXT NOT NULL
);
CREATE TABLE reservations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_no TEXT NOT NULL,
  roasted_lot_id INTEGER NOT NULL REFERENCES roasted_lots(id),
  qty_grams INTEGER NOT NULL CHECK (qty_grams > 0),
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'CANCELLED')),
  command_id TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL,
  cancelled_at TEXT
);
CREATE TABLE ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  entry_no TEXT NOT NULL UNIQUE,
  entry_type TEXT NOT NULL,
  account TEXT NOT NULL,
  green_lot_id INTEGER,
  roasted_lot_id INTEGER,
  roast_id INTEGER,
  reservation_id INTEGER,
  qty_kg TEXT,
  qty_grams INTEGER NOT NULL,
  business_date TEXT NOT NULL,
  occurred_at TEXT NOT NULL,
  operation_id TEXT,
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE inventory_counts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  scope TEXT NOT NULL CHECK (scope IN ('GREEN', 'ROASTED')),
  target_id INTEGER NOT NULL,
  counted_grams INTEGER NOT NULL,
  delta_grams INTEGER NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  counted_by TEXT NOT NULL,
  counted_at TEXT NOT NULL,
  business_date TEXT NOT NULL,
  command_id TEXT NOT NULL UNIQUE
);
CREATE TABLE commands (
  command_id TEXT PRIMARY KEY,
  endpoint TEXT NOT NULL,
  body_hash TEXT NOT NULL,
  status_code INTEGER NOT NULL,
  response_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_roasts_status ON roasts(status);
CREATE INDEX idx_roasts_green ON roasts(green_lot_id);
CREATE INDEX idx_roasted_roast ON roasted_lots(roast_id);
CREATE INDEX idx_reservations_lot ON reservations(roasted_lot_id, status);
CREATE INDEX idx_ledger_account ON ledger(account);
CREATE INDEX idx_ledger_business_date ON ledger(business_date);
CREATE INDEX idx_ledger_roast ON ledger(roast_id);
CREATE INDEX idx_ledger_green ON ledger(green_lot_id);
CREATE INDEX idx_ledger_roasted ON ledger(roasted_lot_id);
"""

MIGRATIONS = [(1, SCHEMA_SQL)]


def apply_migrations(conn) -> None:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
    applied = {r["version"] for r in conn.execute("SELECT version FROM schema_migrations")}
    for version, sql in MIGRATIONS:
        if version in applied:
            continue
        conn.executescript(sql)
        conn.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))", (version,))


def ensure_schema() -> None:
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        apply_migrations(conn)
    finally:
        conn.close()
