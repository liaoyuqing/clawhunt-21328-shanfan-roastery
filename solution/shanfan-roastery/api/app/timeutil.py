import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")
FMT = "%Y-%m-%dT%H:%M:%SZ"


def parse_iso(value: str) -> datetime:
    return datetime.strptime(value, FMT).replace(tzinfo=timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime(FMT)


def now_utc() -> datetime:
    override = os.environ.get("SHANFAN_NOW")
    if override:
        return parse_iso(override.strip())
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return iso(now_utc())


def business_date(value) -> str:
    dt = parse_iso(value) if isinstance(value, str) else value
    return dt.astimezone(SHANGHAI).strftime("%Y-%m-%d")


def day_bounds_utc(day: str):
    start = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=SHANGHAI)
    end = start + timedelta(days=1)
    return iso(start), iso(end)


def month_bounds_utc(month: str):
    year, mon = [int(x) for x in month.split("-")]
    start = datetime(year, mon, 1, tzinfo=SHANGHAI)
    if mon == 12:
        end = datetime(year + 1, 1, 1, tzinfo=SHANGHAI)
    else:
        end = datetime(year, mon + 1, 1, tzinfo=SHANGHAI)
    return iso(start), iso(end)


def month_days(month: str) -> list:
    import calendar
    year, mon = [int(x) for x in month.split("-")]
    count = calendar.monthrange(year, mon)[1]
    return ["%04d-%02d-%02d" % (year, mon, day) for day in range(1, count + 1)]
