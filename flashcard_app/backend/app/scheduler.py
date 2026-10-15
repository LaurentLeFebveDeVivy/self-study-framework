"""SM-2 style spaced-repetition scheduling.

Ratings: 0 = Again (forgot), 1 = Hard, 2 = Good, 3 = Easy.

A card rated Again re-enters the queue after 10 minutes and loses its streak;
successful reviews grow the interval (1 day, 6 days, then interval * ease).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

AGAIN, HARD, GOOD, EASY = 0, 1, 2, 3
MIN_EASE = 1.3
RELEARN_MINUTES = 10


@dataclass
class Schedule:
    ease: float
    interval_days: float
    repetitions: int
    lapses: int
    due_at: str  # UTC ISO timestamp


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


def review(ease: float, interval_days: float, repetitions: int, lapses: int,
           rating: int) -> Schedule:
    now = now_utc()

    if rating == AGAIN:
        ease = max(MIN_EASE, ease - 0.20)
        return Schedule(ease, 0.0, 0, lapses + 1,
                        iso(now + timedelta(minutes=RELEARN_MINUTES)))

    if rating == HARD:
        ease = max(MIN_EASE, ease - 0.15)
        interval = max(1.0, interval_days * 1.2) if repetitions > 0 else 1.0
    elif rating == GOOD:
        if repetitions == 0:
            interval = 1.0
        elif repetitions == 1:
            interval = 6.0
        else:
            interval = interval_days * ease
    else:  # EASY
        ease = ease + 0.15
        interval = max(2.0, interval_days * ease * 1.3) if repetitions > 0 else 2.0

    interval = round(min(interval, 365.0), 1)
    return Schedule(round(ease, 2), interval, repetitions + 1, lapses,
                    iso(now + timedelta(days=interval)))
