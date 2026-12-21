from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ist_today():
    return datetime.now(IST).date()


def ist_now() -> datetime:
    return datetime.now(IST)
