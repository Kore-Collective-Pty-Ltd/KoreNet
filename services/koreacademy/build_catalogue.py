"""Build the vendored KoreAcademy institutional curriculum catalogue.

This is a *build-time* script (not imported by the running portal). It loads the
canonical curriculum definition that lives outside the service tree
(``docs/whitepapers/build/courses/curriculum.py``) by temporarily placing that
directory on ``sys.path``, iterates every registered ``Unit``, and freezes the
data into a self-contained JSON file the runtime loader can read with zero env
and zero external imports:

    services/koreacademy/data/curriculum_catalogue.json

Run from the repository root::

    python services/koreacademy/build_catalogue.py

The portal MUST NOT import ``curriculum.py`` directly. Regenerate the JSON
whenever the curriculum changes.
"""

from __future__ import annotations

import importlib
import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List

_LOG = logging.getLogger("koreacademy.build_catalogue")

# ----------------------------------------------------------------- locations
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.abspath(os.path.join(_THIS_DIR, "..", ".."))
_CURRICULUM_DIR = os.path.join(_REPO_ROOT, "docs", "whitepapers", "build", "courses")
_DATA_DIR = os.path.join(_THIS_DIR, "data")
_OUTPUT_PATH = os.path.join(_DATA_DIR, "curriculum_catalogue.json")
_SOURCE = "docs/whitepapers/build/courses/curriculum.py"

# Human-friendly programme labels keyed by the curriculum ``programme`` slug.
_PROGRAMME_LABELS: Dict[str, str] = {
    "kore-academy": "Kore Academy",
    "korechain-dlt": "KoreChain-DLT",
    "role-family": "Role Family",
}

# Defaults applied to orientation units (role families carry no level ladder).
_ORIENTATION_DEFAULTS: Dict[str, Any] = {
    "level_name": "Orientation",
    "level_code": "ORI",
    "duration_weeks": 4,
    "contact_hours": 48,
    "self_study_hours": 72,
    "written_weight": 40,
    "lab_weight": 40,
    "viva_weight": 20,
    "pass_threshold": 60,
    "distinction_threshold": 80,
    "bloom_ceiling": "Understand / Apply",
    "prerequisites": [],
}


def _log(severity: str, message: str, **ctx: Any) -> None:
    """Emit a single structured JSON log line (no secrets / PII)."""

    entry = {
        "severity": severity,
        "message": message,
        "source": "koreacademy.build_catalogue",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **{k: v for k, v in ctx.items() if v is not None},
    }
    _LOG.log(getattr(logging, severity, logging.INFO), json.dumps(entry))


def _import_curriculum():
    """Import ``curriculum`` by placing its directory on ``sys.path``."""

    if _CURRICULUM_DIR not in sys.path:
        sys.path.insert(0, _CURRICULUM_DIR)
    return importlib.import_module("curriculum")


def _unit_to_record(unit: Any) -> Dict[str, Any]:
    """Flatten a curriculum ``Unit`` into a JSON-serialisable record."""

    track = unit.track
    level = unit.level or {}

    if unit.level_key == "orientation":
        defaults = _ORIENTATION_DEFAULTS
        level_name = defaults["level_name"]
        level_code = defaults["level_code"]
        duration_weeks = defaults["duration_weeks"]
        contact_hours = defaults["contact_hours"]
        self_study_hours = defaults["self_study_hours"]
        written_weight = defaults["written_weight"]
        lab_weight = defaults["lab_weight"]
        viva_weight = defaults["viva_weight"]
        pass_threshold = defaults["pass_threshold"]
        distinction_threshold = defaults["distinction_threshold"]
        bloom_ceiling = defaults["bloom_ceiling"]
        prerequisites = list(defaults["prerequisites"])
    else:
        level_name = level.get("name", "")
        level_code = level.get("code", "")
        duration_weeks = level.get("duration_weeks")
        contact_hours = level.get("contact_hours")
        self_study_hours = level.get("self_study_hours")
        written_weight = level.get("written_weight")
        lab_weight = level.get("lab_weight")
        viva_weight = level.get("viva_weight")
        pass_threshold = level.get("pass_threshold")
        distinction_threshold = level.get("distinction_threshold")
        bloom_ceiling = level.get("bloom_ceiling", "")
        prerequisites = list(level.get("prerequisites", []))

    return {
        "credential_code": unit.credential_code,
        "programme": unit.programme,
        "programme_label": _PROGRAMME_LABELS.get(unit.programme, unit.programme),
        "track_code": track.code,
        "track_slug": track.slug,
        "track_name": track.name,
        "track_tagline": track.tagline,
        "level_key": unit.level_key,
        "level_name": level_name,
        "level_code": level_code,
        "reference": unit.reference,
        "title": unit.title,
        "duration_weeks": duration_weeks,
        "contact_hours": contact_hours,
        "self_study_hours": self_study_hours,
        "written_weight": written_weight,
        "lab_weight": lab_weight,
        "viva_weight": viva_weight,
        "pass_threshold": pass_threshold,
        "distinction_threshold": distinction_threshold,
        "bloom_ceiling": bloom_ceiling,
        "prerequisites": prerequisites,
        "anchor_modules": list(track.anchor_modules),
        "regulatory_anchors": list(track.regulatory_anchors),
        "doctrinal_pillars": list(track.doctrinal_pillars),
        "concepts": [{"name": name, "desc": desc} for name, desc in track.concepts],
    }


def build() -> Dict[str, Any]:
    """Build the catalogue dict (units + meta) from ``curriculum.UNITS``."""

    curriculum = _import_curriculum()
    units: List[Dict[str, Any]] = [_unit_to_record(unit) for unit in curriculum.UNITS]

    by_programme: Dict[str, int] = {}
    for record in units:
        label = record["programme_label"]
        by_programme[label] = by_programme.get(label, 0) + 1

    return {
        "meta": {
            "total_units": len(units),
            "by_programme": by_programme,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": _SOURCE,
        },
        "units": units,
    }


def main() -> int:
    catalogue = build()
    os.makedirs(_DATA_DIR, exist_ok=True)
    with open(_OUTPUT_PATH, "w", encoding="utf-8") as fh:
        json.dump(catalogue, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    _log(
        "INFO",
        "Curriculum catalogue written",
        operation="build_catalogue",
        output=os.path.relpath(_OUTPUT_PATH, _REPO_ROOT),
        total_units=catalogue["meta"]["total_units"],
        by_programme=catalogue["meta"]["by_programme"],
    )
    print(
        f"Wrote {catalogue['meta']['total_units']} units to "
        f"{os.path.relpath(_OUTPUT_PATH, _REPO_ROOT)}"
    )
    for label, count in catalogue["meta"]["by_programme"].items():
        print(f"  {label}: {count}")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    raise SystemExit(main())
