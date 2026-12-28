from datetime import datetime
from decimal import Decimal
from .db import connect
from .errors import ApiError
from .timeutil import business_date, day_bounds_utc, month_bounds_utc, month_days


def _validate_date(date: str) -> str:
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise ApiError(422, "INVALID_DATE", "date 需为 YYYY-MM-DD")
    return date


def _validate_month(month: str) -> str:
    if len(month) != 7 or month[4] != "-" or not month[:4].isdigit() or not month[5:].isdigit():
        raise ApiError(422, "INVALID_MONTH", "month 需为 YYYY-MM")
    if not 1 <= int(month[5:]) <= 12:
        raise ApiError(422, "INVALID_MONTH", "month 需为 YYYY-MM")
    return month


def _yield_percent(green: int, output: int) -> str:
    if green <= 0:
        return "0.00"
    return format((Decimal(output) * Decimal(100) / Decimal(green)).quantize(Decimal("0.01")), "f")


def daily(date=None, month=None) -> dict:
    if date is not None:
        date = _validate_date(date)
        days = [date]
        start_utc, end_utc = day_bounds_utc(date)
        month_out = None
    elif month is not None:
        month = _validate_month(month)
        days = month_days(month)
        start_utc, end_utc = month_bounds_utc(month)
        month_out = month
    else:
        raise ApiError(422, "MISSING_PARAM", "需要 date 或 month")
    conn = connect()
    try:
        buckets = {}
        for day in days:
            buckets[day] = {"roasts": [], "reservations": []}
        roast_rows = conn.execute(
            "SELECT * FROM roasts WHERE status = 'COMPLETED' AND completed_at >= ? AND completed_at < ?", (start_utc, end_utc)).fetchall()
        for r in roast_rows:
            key = business_date(r["completed_at"])
            if key in buckets:
                buckets[key]["roasts"].append(r)
        res_rows = conn.execute(
            "SELECT * FROM reservations WHERE status = 'ACTIVE' AND created_at >= ? AND created_at < ?", (start_utc, end_utc)).fetchall()
        for r in res_rows:
            key = business_date(r["created_at"])
            if key in buckets:
                buckets[key]["reservations"].append(r)
        rows = []
        for day in days:
            roasts = buckets[day]["roasts"]
            reservations = buckets[day]["reservations"]
            green = sum(int(r["green_input_grams"] or 0) for r in roasts)
            output = sum(int(r["output_grams"] or 0) for r in roasts)
            rows.append({
                "date": day, "completedCount": len(roasts),
                "greenInputGrams": green, "outputGrams": output,
                "yieldPercent": _yield_percent(green, output),
                "reservedCount": len(reservations),
                "reservedGrams": sum(int(r["qty_grams"]) for r in reservations),
            })
        totals = {
            "completedCount": sum(r["completedCount"] for r in rows),
            "greenInputGrams": sum(r["greenInputGrams"] for r in rows),
            "outputGrams": sum(r["outputGrams"] for r in rows),
            "reservedCount": sum(r["reservedCount"] for r in rows),
            "reservedGrams": sum(r["reservedGrams"] for r in rows),
        }
        totals["yieldPercent"] = _yield_percent(totals["greenInputGrams"], totals["outputGrams"])
        return {"date": date, "month": month_out, "days": rows, "totals": totals}
    finally:
        conn.close()
