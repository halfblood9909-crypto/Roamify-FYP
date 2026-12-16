"""Date-only business rules use Pakistan time, independent of the host."""
from datetime import datetime, timedelta, timezone


def today_in_pakistan():
    return datetime.now(timezone(timedelta(hours=5))).date()
