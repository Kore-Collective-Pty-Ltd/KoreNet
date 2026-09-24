"""Enhancement #22 — Cutoff-Time, Calendar, Holiday & Operating Window Service.

Centralizes the "when can this rail move money" question for every rail:
business-day calendars, holidays, daily open/close windows, submission cutoffs,
and value-date derivation. All times are modelled in UTC minutes-from-midnight
and every method takes an explicit ``now`` (or defaults to :func:`utcnow`) so the
logic is fully deterministic and unit-testable.

Instant rails (RTP / PayShap) are modelled as 24/7 with no cutoff, so value date
is always "today".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Dict, List, Optional, Set


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _minutes_of_day(dt: datetime) -> int:
    return dt.hour * 60 + dt.minute


@dataclass
class RailWindow:
    """Operating window + cutoff definition for a single rail."""

    rail: str
    open_days: Set[int] = field(default_factory=lambda: {0, 1, 2, 3, 4})  # Mon-Fri
    holidays: Set[str] = field(default_factory=set)  # ISO date strings
    open_minute: int = 0        # 00:00 UTC
    close_minute: int = 1440    # 24:00 UTC
    cutoff_minute: int = 1440   # same-day value cutoff (UTC minutes)
    instant: bool = False       # 24/7, no cutoff

    def is_business_day(self, d: date) -> bool:
        if self.instant:
            return True
        return d.weekday() in self.open_days and d.isoformat() not in self.holidays

    def is_open(self, now: Optional[datetime] = None) -> bool:
        now = now or utcnow()
        if self.instant:
            return True
        if not self.is_business_day(now.date()):
            return False
        return self.open_minute <= _minutes_of_day(now) < self.close_minute

    def minutes_to_cutoff(self, now: Optional[datetime] = None) -> Optional[int]:
        """Minutes until same-day cutoff, or None if cutoff already passed / not a business day."""
        now = now or utcnow()
        if self.instant:
            return None
        if not self.is_business_day(now.date()):
            return None
        delta = self.cutoff_minute - _minutes_of_day(now)
        return delta if delta > 0 else None

    def before_cutoff(self, now: Optional[datetime] = None) -> bool:
        now = now or utcnow()
        if self.instant:
            return True
        return self.is_business_day(now.date()) and _minutes_of_day(now) < self.cutoff_minute

    def _next_business_day(self, d: date) -> date:
        nxt = d + timedelta(days=1)
        # Bounded search (max ~2 weeks of consecutive holidays) — fail closed if exceeded.
        for _ in range(21):
            if self.is_business_day(nxt):
                return nxt
            nxt += timedelta(days=1)
        raise ValueError(f"no business day found within 21 days after {d} for {self.rail}")

    def value_date(self, now: Optional[datetime] = None) -> date:
        now = now or utcnow()
        if self.instant:
            return now.date()
        if self.is_business_day(now.date()) and _minutes_of_day(now) < self.cutoff_minute:
            return now.date()
        return self._next_business_day(now.date())

    def next_cutoff(self, now: Optional[datetime] = None) -> datetime:
        now = now or utcnow()
        if self.instant:
            return now
        vd = self.value_date(now)
        # If value date is today and we are before cutoff, cutoff is today.
        cutoff_dt = datetime.combine(
            vd, time(self.cutoff_minute // 60 % 24, self.cutoff_minute % 60), tzinfo=timezone.utc
        )
        if self.cutoff_minute >= 1440:  # end-of-day cutoff
            cutoff_dt = datetime.combine(vd, time(23, 59), tzinfo=timezone.utc)
        return cutoff_dt

    def to_dict(self) -> dict:
        return {
            "rail": self.rail,
            "open_days": sorted(self.open_days),
            "holidays": sorted(self.holidays),
            "open_minute": self.open_minute,
            "close_minute": self.close_minute,
            "cutoff_minute": self.cutoff_minute,
            "instant": self.instant,
        }


class OperatingCalendarService:
    """Registry of rail windows with sensible KoreNet defaults."""

    def __init__(self) -> None:
        self._windows: Dict[str, RailWindow] = {}
        self._install_defaults()

    def _install_defaults(self) -> None:
        # SAMOS RTGS (ZAR): Mon-Fri, cutoff 15:00 UTC (~17:00 SAST).
        self.register(RailWindow("SAMOS_RTGS", cutoff_minute=15 * 60, close_minute=16 * 60))
        # SWIFT GPI (cross-border wires): Mon-Fri, cutoff 14:00 UTC.
        self.register(RailWindow("SWIFT_GPI", cutoff_minute=14 * 60, close_minute=17 * 60))
        # PayShap / RTP: 24/7 instant.
        self.register(RailWindow("PAYSHAP", instant=True))
        self.register(RailWindow("RTP", instant=True))
        # EFT (batch): Mon-Fri, cutoff 12:00 UTC.
        self.register(RailWindow("EFT", cutoff_minute=12 * 60, close_minute=15 * 60))
        # Internal sweeps/prefunds: always open (in-book movements).
        self.register(RailWindow("INTERNAL_SWEEP", instant=True))
        self.register(RailWindow("INTERNAL_PREFUND", instant=True))

    def register(self, window: RailWindow) -> RailWindow:
        self._windows[window.rail] = window
        return window

    def get(self, rail: str) -> RailWindow:
        window = self._windows.get(rail)
        if window is None:
            raise KeyError(f"no operating window registered for rail '{rail}'")
        return window

    def try_get(self, rail: str) -> Optional[RailWindow]:
        return self._windows.get(rail)

    def rails(self) -> List[str]:
        return sorted(self._windows.keys())

    def is_open(self, rail: str, now: Optional[datetime] = None) -> bool:
        return self.get(rail).is_open(now)

    def value_date(self, rail: str, now: Optional[datetime] = None) -> date:
        return self.get(rail).value_date(now)

    def status(self, now: Optional[datetime] = None) -> dict:
        now = now or utcnow()
        return {
            "as_of": now.isoformat(),
            "rails": {
                rail: {
                    "open": w.is_open(now),
                    "before_cutoff": w.before_cutoff(now),
                    "minutes_to_cutoff": w.minutes_to_cutoff(now),
                    "value_date": w.value_date(now).isoformat(),
                    "instant": w.instant,
                }
                for rail, w in self._windows.items()
            },
        }
