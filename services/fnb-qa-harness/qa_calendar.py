"""Resolve FNB QA business dates from the bank-issued QA plan.

FNB's QA environment runs on its own calendar: a payment's ``requestedExecutionDate``
must be a QA date, not today's real date. The offset is NOT constant -- the
2026 September plan contains offsets of 17, 18, 22, 23 and 24 days -- so it can
never be computed from the system clock. It is resolved from the map that FNB
issued, and an unmapped date is a refusal rather than a guess.

The map is baked into the image at ``config/fnb/qa-calendar.json`` and can be
replaced at runtime by a ConfigMap mounted over ``FNB_QA_CALENDAR_PATH``, so a
new plan from FNB is a config roll rather than an image rebuild.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _bundled_default() -> Path:
    """Find the baked-in plan under either the repo tree or the container's flat /app."""
    here = Path(__file__).resolve()
    for base in here.parents:
        candidate = base / "config" / "fnb" / "qa-calendar.json"
        if candidate.is_file():
            return candidate
    return here.parent / "config" / "fnb" / "qa-calendar.json"


_BUNDLED = _bundled_default()

_lock = threading.Lock()
_cache: Dict[str, Tuple[float, dict]] = {}


class QaCalendarError(RuntimeError):
    """The QA date cannot be resolved. Never fall back to the system clock."""


def calendar_path(override: str = "") -> Path:
    return Path(override or os.environ.get("FNB_QA_CALENDAR_PATH", "").strip() or _BUNDLED)


def load(override: str = "") -> dict:
    """Load the plan, re-reading when it changes so a ConfigMap roll takes effect."""
    target = calendar_path(override)
    try:
        stamp = target.stat().st_mtime
    except OSError as exc:
        raise QaCalendarError(f"FNB QA calendar not readable at {target}: {exc}") from exc

    key = str(target)
    with _lock:
        cached = _cache.get(key)
        if cached and cached[0] == stamp:
            return cached[1]
    try:
        doc = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise QaCalendarError(f"FNB QA calendar at {target} is unreadable: {exc}") from exc
    if not isinstance(doc, dict) or not doc.get("map"):
        raise QaCalendarError(f"FNB QA calendar at {target} contains no date map")
    with _lock:
        _cache[key] = (stamp, doc)
    return doc


def qa_date_for(actual: date, *, override: str = "") -> str:
    """QA business date for a real calendar date, as an ISO string."""
    doc = load(override)
    wanted = actual.isoformat()
    for entry in doc["map"]:
        if entry.get("actualDate") == wanted:
            return entry["qaDate"]
    first, last = coverage(override=override)
    raise QaCalendarError(
        f"{wanted} is not in the FNB QA plan (covers {first}..{last}). "
        "Weekends and plan gaps have no QA date; request an updated plan from FNB "
        "rather than extrapolating an offset."
    )


def qa_holiday(qa: str, *, override: str = "") -> Optional[str]:
    """Region whose public holiday falls on this QA date, if any."""
    for entry in load(override).get("holidays", []):
        if entry.get("qaDate") == qa:
            return entry.get("region")
    return None


def coverage(*, override: str = "") -> Tuple[str, str]:
    dates = sorted(e["actualDate"] for e in load(override)["map"])
    return dates[0], dates[-1]


def offsets(*, override: str = "") -> List[int]:
    return sorted(
        {
            (date.fromisoformat(e["qaDate"]) - date.fromisoformat(e["actualDate"])).days
            for e in load(override)["map"]
        }
    )


def plan_status(
    today: Optional[date] = None, *, override: str = "", warn_days: int = 5
) -> Dict[str, Any]:
    """Plan coverage relative to today, so expiry is visible before it bites."""
    today = today or date.today()
    first, last = coverage(override=override)
    remaining = (date.fromisoformat(last) - today).days
    doc = load(override)
    status: Dict[str, Any] = {
        "coverageFrom": first,
        "coverageTo": last,
        "daysRemaining": remaining,
        "expired": remaining < 0,
        "expiringSoon": 0 <= remaining <= warn_days,
        "mappedDays": len(doc["map"]),
        "distinctOffsets": offsets(override=override),
        "sourceFile": doc.get("source", {}).get("file", ""),
        "sourceAnomalies": len(doc.get("sourceAnomalies", [])),
    }
    try:
        qa = qa_date_for(today, override=override)
        status["qaDateToday"] = qa
        status["qaHolidayToday"] = qa_holiday(qa, override=override)
    except QaCalendarError as exc:
        status["qaDateToday"] = None
        status["qaDateTodayRefusal"] = str(exc)
    return status
