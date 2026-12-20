from datetime import UTC, datetime

from sqlalchemy.orm import DeclarativeBase


def utcnow() -> datetime:
    """All timestamps are stored in UTC (blueprint 11.1)."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass
