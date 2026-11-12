"""Timestamps are stored as canonical UTC text, so string order equals time order."""

from datetime import UTC, datetime


def canonical_timestamp(value: str) -> str:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include a time zone")
    return _format(parsed.astimezone(UTC))


def now_timestamp() -> str:
    return _format(datetime.now(UTC))


def _format(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")
