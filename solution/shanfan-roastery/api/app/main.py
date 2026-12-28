import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from . import backfill, counts as count_service
from . import inventory, ledger as ledger_service, migrations, reports as report_service
from . import reservations as reservation_service
from . import roasts as roast_service
from .db import connect
from .errors import ApiError
from .schemas import CancelIn, CompleteIn, CountIn, ReopenIn, ReservationIn, VoidIn


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrations.ensure_schema()
    if os.environ.get("SHANFAN_BACKFILL", "on") != "off":
        conn = connect()
        try:
            backfill.run(conn)
        finally:
            conn.close()
    yield


app = FastAPI(title="山矾烘焙所 API", version="1.0.0", lifespan=lifespan)


@app.exception_handler(ApiError)
async def _api_error(request: Request, exc: ApiError):
    return JSONResponse(status_code=exc.status, content={"detail": {"code": exc.code, "message": exc.message, **exc.extra}})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/green-lots")
def list_green_lots(q: str | None = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    conn = connect()
    try:
        return inventory.list_green_lots(conn, q=q, limit=limit, offset=offset)
    finally:
        conn.close()


@app.get("/api/v1/green-lots/{lot_id}")
def get_green_lot(lot_id: int):
    conn = connect()
    try:
        return inventory.get_green_lot_detail(conn, lot_id)
    finally:
        conn.close()


@app.get("/api/v1/roasts")
def list_roasts(status: str | None = None, q: str | None = None, greenLotId: int | None = None,
                limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    conn = connect()
    try:
        return roast_service.list_roasts(conn, status=status, q=q, green_lot_id=greenLotId, limit=limit, offset=offset)
    finally:
        conn.close()


@app.get("/api/v1/roasts/{roast_id}")
def get_roast(roast_id: int):
    conn = connect()
    try:
        return roast_service.get_roast_detail(conn, roast_id)
    finally:
        conn.close()


@app.post("/api/v1/roasts/{roast_id}/complete")
def complete_roast(roast_id: int, payload: CompleteIn):
    return roast_service.complete_roast(roast_id, payload)


@app.post("/api/v1/roasts/{roast_id}/void")
def void_roast(roast_id: int, payload: VoidIn):
    return roast_service.void_roast(roast_id, payload)


@app.post("/api/v1/roasts/{roast_id}/reopen")
def reopen_roast(roast_id: int, payload: ReopenIn):
    return roast_service.reopen_roast(roast_id, payload)


@app.get("/api/v1/roasted-lots")
def list_roasted_lots(status: str | None = None, q: str | None = None, roastId: int | None = None,
                      limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    conn = connect()
    try:
        return inventory.list_roasted_lots(conn, status=status, q=q, roast_id=roastId, limit=limit, offset=offset)
    finally:
        conn.close()


@app.get("/api/v1/roasted-lots/{lot_id}")
def get_roasted_lot(lot_id: int):
    conn = connect()
    try:
        return inventory.get_roasted_lot_detail(conn, lot_id)
    finally:
        conn.close()


@app.get("/api/v1/reservations")
def list_reservations(roastedLotId: int | None = None, status: str | None = None, orderNo: str | None = None,
                      limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    conn = connect()
    try:
        return reservation_service.list_reservations(conn, roasted_lot_id=roastedLotId, status=status, order_no=orderNo, limit=limit, offset=offset)
    finally:
        conn.close()


@app.post("/api/v1/reservations")
def create_reservation(payload: ReservationIn):
    return reservation_service.create_reservation(payload)


@app.post("/api/v1/reservations/{reservation_id}/cancel")
def cancel_reservation(reservation_id: int, payload: CancelIn):
    return reservation_service.cancel_reservation(reservation_id, payload)


@app.get("/api/v1/ledger")
def list_ledger(account: str | None = None, entryType: str | None = None, businessDate: str | None = None,
                dateFrom: str | None = None, dateTo: str | None = None, roastId: int | None = None,
                greenLotId: int | None = None, roastedLotId: int | None = None, reservationId: int | None = None,
                entryNo: str | None = None, limit: int = Query(200, ge=1, le=10000), offset: int = Query(0, ge=0)):
    conn = connect()
    try:
        return ledger_service.list_entries(conn, account=account, entry_type=entryType, business_date=businessDate,
            date_from=dateFrom, date_to=dateTo, roast_id=roastId, green_lot_id=greenLotId,
            roasted_lot_id=roastedLotId, reservation_id=reservationId, entry_no=entryNo, limit=limit, offset=offset)
    finally:
        conn.close()


@app.get("/api/v1/ledger/summary")
def ledger_summary(account: str | None = None):
    conn = connect()
    try:
        return ledger_service.summary(conn, account=account)
    finally:
        conn.close()


@app.get("/api/v1/inventory/counts")
def list_counts(scope: str | None = None, targetId: int | None = None,
                limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    conn = connect()
    try:
        return count_service.list_counts(conn, scope=scope, target_id=targetId, limit=limit, offset=offset)
    finally:
        conn.close()


@app.post("/api/v1/inventory/counts")
def create_count(payload: CountIn):
    return count_service.create_count(payload)


@app.get("/api/v1/reports/daily")
def daily_report(date: str | None = None, month: str | None = None):
    return report_service.daily(date=date, month=month)

@app.post("/api/v1/maintenance/backfill")
def maintenance_backfill():
    return backfill.run_standalone()
