"""Runtime loader for the vendored KoreAcademy institutional curriculum.

This module is imported by the running portal. It reads the frozen JSON produced
by ``build_catalogue.py`` (``data/curriculum_catalogue.json``, resolved relative
to *this* file) and exposes a small read-only public API over it.

Design constraints (per AGENTS.md - fail-open, no secrets/PII):

  * Imports with **zero environment** - no env vars, no network, no Flask.
  * Never imports ``curriculum.py`` (that lives outside the service tree).
  * Degrades gracefully: if the JSON is missing or malformed, every accessor
    returns an empty value (``{}`` / ``[]``) and never raises.

Public API:

  * ``load() -> dict``               - parsed JSON (cached); ``{}`` if missing.
  * ``units() -> list``              - list of unit records.
  * ``unit(credential_code) -> dict|None``
  * ``programmes() -> list``         - ``[{key, label, count}]``.
  * ``tracks() -> list``             - ``[{programme, track_code, track_name,
                                          track_slug, units}]``.
  * ``by_programme() -> dict``       - ``{programme_label: [unit, ...]}``.
  * ``stats() -> dict``              - catalogue meta summary.

  * ``INSTITUTIONAL_UNITS``          - module-level list accessor (lazy).
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

_LOG = logging.getLogger("koreacademy.catalogue_full")

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_CATALOGUE_PATH = os.path.join(_THIS_DIR, "data", "curriculum_catalogue.json")
_SOURCE = "docs/whitepapers/build/courses/curriculum.py"

# Parsed-JSON cache. ``None`` means "not yet loaded"; ``{}`` is a valid (empty)
# loaded state when the file is missing / malformed.
_CACHE: Optional[Dict[str, Any]] = None


def _log_warning(message: str, **ctx: Any) -> None:
    """Emit a single structured JSON warning (best-effort, never raises)."""

    try:
        entry = {
            "severity": "WARNING",
            "message": message,
            "source": "koreacademy.catalogue_full",
            **{k: v for k, v in ctx.items() if v is not None},
        }
        _LOG.warning(json.dumps(entry))
    except Exception:
        pass


def load() -> Dict[str, Any]:
    """Return the parsed catalogue JSON (cached). ``{}`` if missing/malformed."""

    global _CACHE
    if _CACHE is not None:
        return _CACHE

    try:
        with open(_CATALOGUE_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            _log_warning(
                "Catalogue JSON is not an object; ignoring",
                operation="load",
                path=_CATALOGUE_PATH,
            )
            data = {}
    except FileNotFoundError:
        _log_warning(
            "Catalogue JSON not found; serving empty catalogue",
            operation="load",
            path=_CATALOGUE_PATH,
        )
        data = {}
    except (ValueError, OSError) as exc:
        _log_warning(
            "Catalogue JSON unreadable; serving empty catalogue",
            operation="load",
            path=_CATALOGUE_PATH,
            error=str(exc),
        )
        data = {}

    _CACHE = data
    return _CACHE


def reload() -> Dict[str, Any]:
    """Drop the cache and re-read from disk. Useful in tests/build loops."""

    global _CACHE
    _CACHE = None
    return load()


def units() -> List[Dict[str, Any]]:
    """Return the list of unit records (empty list if catalogue missing)."""

    data = load()
    value = data.get("units", [])
    return value if isinstance(value, list) else []


def unit(credential_code: str) -> Optional[Dict[str, Any]]:
    """Return the unit with the given credential code, or ``None``."""

    if not credential_code:
        return None
    for record in units():
        if record.get("credential_code") == credential_code:
            return record
    return None


def programmes() -> List[Dict[str, Any]]:
    """Return ``[{key, label, count}]`` ordered by first appearance."""

    out: List[Dict[str, Any]] = []
    index: Dict[str, Dict[str, Any]] = {}
    for record in units():
        key = record.get("programme", "")
        label = record.get("programme_label", key)
        entry = index.get(key)
        if entry is None:
            entry = {"key": key, "label": label, "count": 0}
            index[key] = entry
            out.append(entry)
        entry["count"] += 1
    return out


def tracks() -> List[Dict[str, Any]]:
    """Return one row per (programme, track) with a unit count."""

    out: List[Dict[str, Any]] = []
    index: Dict[tuple, Dict[str, Any]] = {}
    for record in units():
        key = (record.get("programme", ""), record.get("track_code", ""))
        entry = index.get(key)
        if entry is None:
            entry = {
                "programme": record.get("programme", ""),
                "track_code": record.get("track_code", ""),
                "track_name": record.get("track_name", ""),
                "track_slug": record.get("track_slug", ""),
                "units": 0,
            }
            index[key] = entry
            out.append(entry)
        entry["units"] += 1
    return out


def by_programme() -> Dict[str, List[Dict[str, Any]]]:
    """Group unit records by their human-friendly programme label."""

    out: Dict[str, List[Dict[str, Any]]] = {}
    for record in units():
        label = record.get("programme_label", record.get("programme", ""))
        out.setdefault(label, []).append(record)
    return out


def stats() -> Dict[str, Any]:
    """Return a meta summary of the loaded catalogue."""

    meta = load().get("meta", {})
    if not isinstance(meta, dict):
        meta = {}
    return {
        "total_units": meta.get("total_units", len(units())),
        "programmes": len(programmes()),
        "tracks": len(tracks()),
        "generated_at": meta.get("generated_at"),
        "source": meta.get("source", _SOURCE),
    }


class _UnitsProxy:
    """Lazy, list-like accessor so ``INSTITUTIONAL_UNITS`` reflects disk."""

    def _data(self) -> List[Dict[str, Any]]:
        return units()

    def __iter__(self):
        return iter(self._data())

    def __len__(self) -> int:
        return len(self._data())

    def __getitem__(self, index):
        return self._data()[index]

    def __bool__(self) -> bool:
        return bool(self._data())

    def __repr__(self) -> str:
        return repr(self._data())


INSTITUTIONAL_UNITS = _UnitsProxy()
