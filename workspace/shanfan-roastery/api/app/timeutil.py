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
    if isinstance(value, str):
        return value[:10]
    return iso(value)[:10]


def month_days(month: str) -> list:
    import calendar
    year, mon = [int(x) for x in month.split("-")]
    count = calendar.monthrange(year, mon)[1]
    return ["%04d-%02d-%02d" % (year, mon, day) for day in range(1, count + 1)]
