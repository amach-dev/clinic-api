"""Shared clinic clock for business rules and date-sensitive queries."""

from datetime import datetime, timedelta, timezone


# Algeria uses a fixed UTC+01:00 offset. The clinic stores its local
# DateTime values as naive datetimes, so return the same representation.
CLINIC_TIME_ZONE = timezone(timedelta(hours=1), "Africa/Algiers")


def clinic_now() -> datetime:
    """Return the current clinic-local time as a naive datetime."""
    return datetime.now(CLINIC_TIME_ZONE).replace(tzinfo=None)
