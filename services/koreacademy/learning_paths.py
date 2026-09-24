"""KoreAcademy personalized learning paths and recommendations.

Dependency-free, fail-open module that builds curated sovereign-stack learning
paths and next-course recommendations over the *live* course registry defined in
``courses.py``. It invents no new courses: every path is composed only of course
ids that actually exist in ``COURSES`` (validated via ``courses.course``).

Design constraints (per AGENTS.md):

  * Imports with zero environment - no env vars, no network, no Flask.
  * Pure ASCII; offline-safe; no third-party dependencies.
  * Fail-open: optional ``catalogue_full`` usage is wrapped in try/except and
    every public function returns a safe default rather than raising.

Public API (called by the orchestrator):

  * ``get_paths() -> list``                         curated path dicts.
  * ``path(path_id) -> dict|None``                  one path by id.
  * ``recommend_next(earned_ids, limit=5) -> list`` ordered recommendations.
  * ``path_progress(path_id, earned_ids) -> dict``  completion summary.
  * ``catalogue_overview() -> dict``                institutional catalogue digest.
"""

from __future__ import annotations

from typing import Dict, List, Optional

# ``courses`` lives beside this module. The orchestrator imports both as
# top-level modules (it puts services/koreacademy on sys.path), but we also
# support package-relative import so this module is safe either way.
try:  # pragma: no cover - import-style shim
    from . import courses as _courses  # type: ignore
except Exception:  # pragma: no cover - import-style shim
    import courses as _courses  # type: ignore


# --------------------------------------------------------------------------- #
# Ordering helpers                                                            #
# --------------------------------------------------------------------------- #

# Lower rank = more foundational / earlier in a path.
_LEVEL_RANK = {
    "Foundation": 0,
    "Practitioner": 1,
    "Advanced": 2,
    "Expert": 3,
}


def _level_rank(course: Dict) -> int:
    return _LEVEL_RANK.get(str(course.get("level", "")), 2)


def _pass_mark(course: Dict) -> int:
    try:
        return int(course.get("pass_mark", 70))
    except Exception:
        return 70


def _course_sort_key(course: Dict):
    """Foundational first: lower pass_mark, then lower level, then id."""

    return (_pass_mark(course), _level_rank(course), str(course.get("id", "")))


def _courses_in_track(track_key: str) -> List[Dict]:
    """Return existing courses for a track, foundational-first ordered."""

    try:
        found = _courses.courses_in_track(track_key)
    except Exception:
        found = [
            c for c in getattr(_courses, "COURSES", []) if c.get("track") == track_key
        ]
    valid = [c for c in found if _course_exists(c.get("id"))]
    return sorted(valid, key=_course_sort_key)


def _course_exists(cid: Optional[str]) -> bool:
    if not cid:
        return False
    try:
        return _courses.course(cid) is not None
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# Path definitions                                                            #
# --------------------------------------------------------------------------- #

# Each path is declared by track keys and an optional curated lead order. Course
# ids are derived from the live registry by track (foundational-first), so the
# paths automatically track any future additions to COURSES within those tracks.
_PATH_SPECS = [
    {
        "id": "settlement-operations",
        "title": "Settlement Operations",
        "summary": "Run the KoreNet payment lifecycle end to end - capture, "
        "multi-rail routing, corridor design and settlement reconciliation.",
        "track_keys": ["settlement", "banking"],
    },
    {
        "id": "compliance-and-risk",
        "title": "Compliance and Risk",
        "summary": "Regulatory obligations, evidence-pack discipline and the "
        "zero-trust, least-privilege posture that keeps controls defensible.",
        "track_keys": ["compliance", "security"],
    },
    {
        "id": "validator-dlt",
        "title": "Validator / DLT",
        "summary": "Universal ledger anchoring, LICK signatures and provenance "
        "proofs, hardened with Workload Identity and Key Vault practice.",
        "track_keys": ["ledger", "security"],
    },
    {
        "id": "treasury-and-payments",
        "title": "Treasury and Payments",
        "summary": "Nostro/vostro liquidity, reconciliation and SLA telemetry "
        "alongside the settlement and corridor mechanics that move the money.",
        "track_keys": ["banking", "settlement"],
    },
    {
        "id": "platform-and-fleet",
        "title": "Platform and Fleet Engineering",
        "summary": "Ship and operate the stack: AKS ingress and TLS, plus safe "
        "agent-fleet operation behind MCP tool boundaries and PNR preflight.",
        "track_keys": ["platform", "ai"],
    },
    {
        "id": "business-suite-operations",
        "title": "Business Suite Operations",
        "summary": "The unified-API business modules - BPM, HR, Finance, PMO, "
        "Ticketing and Fleet - and the event-sourced fabric beneath them.",
        "track_keys": ["suite"],
    },
]


def _build_path(spec: Dict) -> Dict:
    """Resolve a path spec into a concrete, validated path dict."""

    ordered_ids: List[str] = []
    seen = set()
    for track_key in spec.get("track_keys", []):
        for course in _courses_in_track(track_key):
            cid = course.get("id")
            if cid and cid not in seen:
                seen.add(cid)
                ordered_ids.append(cid)
    return {
        "id": spec["id"],
        "title": spec["title"],
        "summary": spec["summary"],
        "track_keys": list(spec.get("track_keys", [])),
        "course_ids": ordered_ids,
    }


def get_paths() -> List[Dict]:
    """Return the curated learning-path dicts (only paths with >=1 course)."""

    paths: List[Dict] = []
    for spec in _PATH_SPECS:
        try:
            built = _build_path(spec)
        except Exception:
            continue
        if built["course_ids"]:
            paths.append(built)
    return paths


def path(path_id: str) -> Optional[Dict]:
    """Return the path dict with ``path_id`` or ``None``."""

    if not path_id:
        return None
    for candidate in get_paths():
        if candidate.get("id") == path_id:
            return candidate
    return None


# --------------------------------------------------------------------------- #
# Progress + recommendations                                                  #
# --------------------------------------------------------------------------- #


def path_progress(path_id: str, earned_ids) -> Dict:
    """Return completion stats for a path against the learner's earned ids."""

    earned = _as_id_set(earned_ids)
    target = path(path_id)
    if target is None:
        return {"completed": 0, "total": 0, "percent": 0, "next_course_id": None}

    course_ids = target.get("course_ids", [])
    total = len(course_ids)
    completed = sum(1 for cid in course_ids if cid in earned)
    next_course_id = next((cid for cid in course_ids if cid not in earned), None)
    percent = int(round((completed * 100.0) / total)) if total else 0
    return {
        "completed": completed,
        "total": total,
        "percent": percent,
        "next_course_id": next_course_id,
    }


def recommend_next(earned_ids, limit: int = 5) -> List[Dict]:
    """Return ordered next-course recommendations. Never raises.

    Priority order:
      (a) finish a path the learner has already started,
      (b) foundational first (lower pass_mark, then lower level),
      (c) same-track continuity with what the learner has earned.
    """

    try:
        earned = _as_id_set(earned_ids)
        all_courses = list(getattr(_courses, "COURSES", []))
        candidates = [c for c in all_courses if c.get("id") and c["id"] not in earned]

        earned_tracks = {
            c["track"] for c in all_courses if c.get("id") in earned and c.get("track")
        }
        started_paths = _started_paths(earned)
        started_course_to_path = {}
        for p in started_paths:
            for cid in p.get("course_ids", []):
                if cid not in earned:
                    started_course_to_path.setdefault(cid, p)

        def sort_key(course: Dict):
            cid = course.get("id", "")
            in_started = 0 if cid in started_course_to_path else 1
            same_track = 0 if course.get("track") in earned_tracks else 1
            return (
                in_started,
                _pass_mark(course),
                _level_rank(course),
                same_track,
                cid,
            )

        ranked = sorted(candidates, key=sort_key)

        out: List[Dict] = []
        for course in ranked:
            cid = course.get("id", "")
            out.append(
                {
                    "id": cid,
                    "title": course.get("title", ""),
                    "track_name": course.get("track_name", ""),
                    "reason": _reason_for(
                        course, started_course_to_path, earned_tracks
                    ),
                }
            )
        try:
            cap = int(limit)
        except Exception:
            cap = 5
        if cap < 0:
            cap = 0
        return out[:cap]
    except Exception:
        return []


def _reason_for(course: Dict, started_course_to_path: Dict, earned_tracks) -> str:
    cid = course.get("id", "")
    started = started_course_to_path.get(cid)
    if started is not None:
        return "Completes the '{0}' path you started".format(started.get("title", ""))
    if course.get("track") in earned_tracks:
        return "Continues your {0} track".format(course.get("track_name", "current"))
    level = str(course.get("level", "Foundation"))
    return "{0} course in {1}".format(level, course.get("track_name", "the stack"))


def _started_paths(earned) -> List[Dict]:
    """Paths the learner has begun (>=1 earned) but not yet finished."""

    started: List[Dict] = []
    for p in get_paths():
        course_ids = p.get("course_ids", [])
        if not course_ids:
            continue
        done = sum(1 for cid in course_ids if cid in earned)
        if 0 < done < len(course_ids):
            started.append(p)
    return started


def _as_id_set(earned_ids) -> set:
    if not earned_ids:
        return set()
    try:
        return {str(x) for x in earned_ids}
    except Exception:
        return set()


# --------------------------------------------------------------------------- #
# Institutional catalogue digest (optional, fail-open)                        #
# --------------------------------------------------------------------------- #


def catalogue_overview() -> Dict:
    """Return a compact digest of the full institutional catalogue.

    Uses ``catalogue_full`` when available; returns ``{}`` if that module is
    missing, unreadable, or the catalogue JSON is absent.
    """

    try:
        try:  # pragma: no cover - import-style shim
            from . import catalogue_full as _cat  # type: ignore
        except Exception:  # pragma: no cover - import-style shim
            import catalogue_full as _cat  # type: ignore

        all_units = list(_cat.units())
        if not all_units:
            return {}

        programmes = []
        for entry in _cat.programmes():
            programmes.append(
                {
                    "name": entry.get("label", entry.get("key", "")),
                    "units": int(entry.get("count", 0)),
                }
            )

        total_units = len(all_units)
        try:
            stats = _cat.stats()
            if isinstance(stats, dict) and stats.get("total_units"):
                total_units = int(stats["total_units"])
        except Exception:
            pass

        return {"total_units": total_units, "programmes": programmes}
    except Exception:
        return {}
