"""
Payment Sanctions Screener - Round 13 Feature 5.
Real-time sanctions list screening for payments.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class ScreeningResult(Enum):
    CLEAR = "CLEAR"
    MATCH = "MATCH"
    POTENTIAL_MATCH = "POTENTIAL_MATCH"
    ERROR = "ERROR"

class SanctionsList(Enum):
    OFAC_SDN = "OFAC_SDN"
    EU_SANCTIONS = "EU_SANCTIONS"
    UN_SANCTIONS = "UN_SANCTIONS"
    SA_FIC = "SA_FIC"
    INTERPOL = "INTERPOL"

@dataclass
class SanctionsEntry:
    entry_id: str = field(default_factory=lambda: f"SNE-{uuid.uuid4().hex[:10]}")
    name: str = ""
    aliases: List[str] = field(default_factory=list)
    source_list: SanctionsList = SanctionsList.OFAC_SDN
    country: str = ""
    entity_type: str = "INDIVIDUAL"
    added_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class ScreeningCheck:
    check_id: str = field(default_factory=lambda: f"SCK-{uuid.uuid4().hex[:10]}")
    entity_name: str = ""
    result: ScreeningResult = ScreeningResult.CLEAR
    matched_entries: List[str] = field(default_factory=list)
    lists_checked: List[str] = field(default_factory=list)
    confidence: float = 0.0
    kore_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"check_id": self.check_id, "entity_name": self.entity_name, "result": self.result.value, "matched_entries": self.matched_entries, "lists_checked": self.lists_checked, "confidence": self.confidence, "kore_id": self.kore_id, "created_at": self.created_at}

class PaymentSanctionsScreener:
    """Real-time sanctions list screening."""
    def __init__(self) -> None:
        self._entries: Dict[str, SanctionsEntry] = {}
        self._checks: List[ScreeningCheck] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def add_entry(self, name: str, source_list: str = "OFAC_SDN", country: str = "", aliases: Optional[List[str]] = None) -> SanctionsEntry:
        entry = SanctionsEntry(name=name, source_list=SanctionsList(source_list), country=country, aliases=aliases or [])
        self._entries[entry.entry_id] = entry
        return entry

    def screen_entity(self, entity_name: str, lists_to_check: Optional[List[str]] = None, kore_id: str = "") -> ScreeningCheck:
        check_lists = [SanctionsList(l) for l in lists_to_check] if lists_to_check else list(SanctionsList)
        check = ScreeningCheck(entity_name=entity_name, lists_checked=[l.value for l in check_lists], kore_id=kore_id)
        name_lower = entity_name.lower()
        for entry in self._entries.values():
            if entry.source_list not in check_lists: continue
            all_names = [entry.name.lower()] + [a.lower() for a in entry.aliases]
            for n in all_names:
                if n == name_lower:
                    check.result = ScreeningResult.MATCH
                    check.matched_entries.append(entry.entry_id)
                    check.confidence = 1.0
                    break
                elif name_lower in n or n in name_lower:
                    check.result = ScreeningResult.POTENTIAL_MATCH
                    check.matched_entries.append(entry.entry_id)
                    check.confidence = max(check.confidence, 0.7)
        self._checks.append(check)
        return check

    def get_check(self, check_id: str) -> Optional[ScreeningCheck]:
        return next((c for c in self._checks if c.check_id == check_id), None)

    def list_checks(self, result: Optional[str] = None, limit: int = 100) -> List[ScreeningCheck]:
        checks = self._checks
        if result:
            try:
                r = ScreeningResult(result)
                checks = [c for c in checks if c.result == r]
            except ValueError: pass
        return checks[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_entries": len(self._entries), "total_checks": len(self._checks), "matches": sum(1 for c in self._checks if c.result == ScreeningResult.MATCH), "potential_matches": sum(1 for c in self._checks if c.result == ScreeningResult.POTENTIAL_MATCH), "clear": sum(1 for c in self._checks if c.result == ScreeningResult.CLEAR), "initialized_at": self._initialized_at}
