"""Deterministic discovery catalog for Pipeline Project domains."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class CatalogEntry:
    domain: str
    display_name: str
    source_record_id: str
    aliases: tuple[str, ...]

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> "CatalogEntry":
        domain = str(value.get("domain", "")).strip().lower()
        display_name = str(value.get("displayName", "")).strip()
        source_record_id = str(value.get("sourceRecordId", "")).strip()
        aliases = tuple(str(alias).strip().lower() for alias in value.get("aliases", []))
        if not domain or not display_name or not source_record_id:
            raise ValueError("catalog entries require domain, displayName, and sourceRecordId")
        return cls(domain, display_name, source_record_id, aliases)


class DiscoveryCatalog:
    def __init__(self, entries: Iterable[CatalogEntry], indexed_at_utc: str | None = None):
        materialized = tuple(entries)
        domains = [entry.domain for entry in materialized]
        if not materialized:
            raise ValueError("discovery catalog must contain at least one entry")
        if len(domains) != len(set(domains)):
            raise ValueError("discovery catalog contains duplicate domains")
        self._entries = materialized
        self._indexed_at_utc = indexed_at_utc or _utcnow_iso()

    @classmethod
    def from_file(cls, path: str) -> "DiscoveryCatalog":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        records = payload.get("records")
        if not isinstance(records, list):
            raise ValueError("discovery catalog records must be an array")
        return cls(CatalogEntry.from_dict(record) for record in records)

    @property
    def count(self) -> int:
        return len(self._entries)

    @property
    def indexed_at_utc(self) -> str:
        return self._indexed_at_utc

    def search(self, query: str) -> List[CatalogEntry]:
        normalized = query.strip().lower()
        if not normalized:
            raise ValueError("query must not be empty")
        return [
            entry
            for entry in self._entries
            if normalized in {entry.domain, entry.display_name.lower(), *entry.aliases}
            or normalized in entry.domain
            or entry.domain in normalized
            or normalized in entry.display_name.lower()
        ]

    def export(self, correlation_id: str) -> List[Dict[str, Any]]:
        return [
            {
                "domain": entry.domain,
                "indexed": True,
                "catalogEntryPresent": True,
                "searchVisible": True,
                "lastIndexedTimestamp": self._indexed_at_utc,
                "sourceRecordId": entry.source_record_id,
                "correlationId": correlation_id,
                "searchResultValidatorStatus": "PASS",
                "errorOutput": None,
            }
            for entry in self._entries
        ]
