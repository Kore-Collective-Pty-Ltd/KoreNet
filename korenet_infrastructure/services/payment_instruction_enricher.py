"""Payment Instruction Enricher - Round 26 Feature 1"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class EnrichedInstruction:
    enrichment_id: str = field(default_factory=lambda: f"PIE-{uuid.uuid4().hex[:10]}")
    instruction_id: str = ""
    original_data: Dict[str, Any] = field(default_factory=dict)
    enriched_data: Dict[str, Any] = field(default_factory=dict)
    fields_added: List[str] = field(default_factory=list)
    status: str = "ENRICHED"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"enrichment_id": self.enrichment_id, "instruction_id": self.instruction_id, "original_data": self.original_data, "enriched_data": self.enriched_data, "fields_added": self.fields_added, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentInstructionEnricher:
    """Manages payment instruction enricher."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-instruction-enricher", EnrichedInstruction)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, instruction_id: str = "", original_data: Optional[Dict] = None, enriched_data: Optional[Dict] = None, fields_added: Optional[List] = None, status: str = "", tenant_id: str = "") -> EnrichedInstruction:
        item = EnrichedInstruction(instruction_id=instruction_id, original_data=original_data or {}, enriched_data=enriched_data or {}, fields_added=fields_added or [], status=status, tenant_id=tenant_id)
        self._store[item.enrichment_id] = item
        return item
    def get(self, enrichment_id: str) -> Optional[EnrichedInstruction]:
        return self._store.get(enrichment_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[EnrichedInstruction]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
