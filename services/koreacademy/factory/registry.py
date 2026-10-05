"""Canonical KoreNet Module Registry (load / save / reconcile)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional

from .discovery import ModuleRecord, summarise

REGISTRY_VERSION = "1.0.0"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ModuleRegistry:
    """In-memory registry with JSON persistence and ID-preserving reconcile."""

    def __init__(
        self,
        records: Optional[Iterable[ModuleRecord]] = None,
        meta: Optional[Dict] = None,
    ):
        self._by_id: Dict[str, ModuleRecord] = {}
        for r in records or []:
            self._by_id[r.module_id] = r
        self.meta: Dict = meta or {}

    # ----------------------------------------------------------------- access
    def __len__(self) -> int:
        return len(self._by_id)

    def __iter__(self):
        return iter(
            sorted(
                self._by_id.values(),
                key=lambda r: (r.category, r.canonical_name.lower()),
            )
        )

    def get(self, module_id: str) -> Optional[ModuleRecord]:
        return self._by_id.get(module_id)

    def module_ids(self) -> List[str]:
        """Sorted IDs — stable regardless of insertion order (fresh vs loaded)."""
        return sorted(self._by_id.keys())

    def find(
        self,
        *,
        category: Optional[str] = None,
        school: Optional[str] = None,
        status: str = "active",
    ) -> List[ModuleRecord]:
        out = []
        for r in self:
            if status and r.status != status:
                continue
            if category and r.category != category:
                continue
            if school and r.school != school:
                continue
            out.append(r)
        return out

    def active(self) -> List[ModuleRecord]:
        return [r for r in self if r.status == "active"]

    # -------------------------------------------------------------- reconcile
    def reconcile(self, discovered: Iterable[ModuleRecord]) -> Dict[str, int]:
        """Merge a fresh discovery into the registry.

        * New modules are added.
        * Existing modules are refreshed from discovery but keep their
          coverage / curriculum stamps.
        * Modules no longer discovered are marked ``retired`` (never deleted).
        """
        counts = {"added": 0, "updated": 0, "retired": 0, "reactivated": 0}
        seen = set()
        for new in discovered:
            seen.add(new.module_id)
            old = self._by_id.get(new.module_id)
            if old is None:
                self._by_id[new.module_id] = new
                counts["added"] += 1
                continue
            # Preserve stamps from the previous generation.
            for attr in (
                "school",
                "domain",
                "competencies",
                "training_coverage",
                "certification_coverage",
                "examination_coverage",
                "last_curriculum_generation_date",
                "curriculum_version",
            ):
                setattr(new, attr, getattr(old, attr))
            if old.status == "retired":
                counts["reactivated"] += 1
            new.status = "active"
            self._by_id[new.module_id] = new
            counts["updated"] += 1
        for mid, rec in self._by_id.items():
            if mid not in seen and rec.status == "active":
                rec.status = "retired"
                counts["retired"] += 1
        self.meta["reconciled_at"] = _now()
        self.meta["reconcile_counts"] = counts
        return counts

    # ------------------------------------------------------------ persistence
    def to_dict(self) -> Dict:
        active = self.active()
        return {
            "meta": {
                **self.meta,
                "registry_version": REGISTRY_VERSION,
                "generated_at": _now(),
                "total_modules": len(self._by_id),
                "active_modules": len(active),
                "retired_modules": len(self._by_id) - len(active),
                "summary": summarise(active),
            },
            "modules": [r.to_dict() for r in self],
        }

    def save(self, path: str) -> str:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, separators=(",", ":"), ensure_ascii=False)
            fh.write("\n")
        return path

    @classmethod
    def load(cls, path: str) -> "ModuleRegistry":
        if not os.path.isfile(path):
            return cls()
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        records = []
        for m in data.get("modules", []):
            known = {
                k: v for k, v in m.items() if k in ModuleRecord.__dataclass_fields__
            }
            records.append(ModuleRecord(**known))
        meta = {
            k: v
            for k, v in (data.get("meta") or {}).items()
            if k
            not in (
                "generated_at",
                "summary",
                "total_modules",
                "active_modules",
                "retired_modules",
            )
        }
        return cls(records, meta)
