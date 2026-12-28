from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def utc_iso(dt=None):
    if dt is None:
        dt = utc_now()
    return dt.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def ist_now():
    return datetime.now(IST)


def ist_date_of(iso_value):
    return parse_utc(iso_value).astimezone(IST).date()


def day_bounds(day):
    start = datetime.combine(day, time.min, tzinfo=IST)
    end = start + timedelta(days=1)
    return utc_iso(start), utc_iso(end)


def range_bounds(start_day, end_day):
    start, _ = day_bounds(start_day)
    _, end = day_bounds(end_day)
    return start, end


def each_day(start_day, end_day):
    day = start_day
    while day <= end_day:
        yield day
        day += timedelta(days=1)


def parse_iso_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None
