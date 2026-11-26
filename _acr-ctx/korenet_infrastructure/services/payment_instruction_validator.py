"""Payment Instruction Validator - Round 24 Feature 1"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class InstructionValidation:
    validation_id: str = field(default_factory=lambda: f"PIV-{uuid.uuid4().hex[:10]}")
    instruction_id: str = ""
    rule_set: str = "PASA"
    valid: bool = False
    errors: List[Dict[str, str]] = field(default_factory=list)
    warnings: List[Dict[str, str]] = field(default_factory=list)
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"validation_id": self.validation_id, "instruction_id": self.instruction_id, "rule_set": self.rule_set, "valid": self.valid, "errors": self.errors, "warnings": self.warnings, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentInstructionValidator:
    """Manages payment instruction validator."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-instruction-validator", InstructionValidation)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, instruction_id: str = "", rule_set: str = "", valid: bool = False, errors: Optional[List] = None, warnings: Optional[List] = None, tenant_id: str = "") -> InstructionValidation:
        item = InstructionValidation(instruction_id=instruction_id, rule_set=rule_set, valid=valid, errors=errors or [], warnings=warnings or [], tenant_id=tenant_id)
        self._store[item.validation_id] = item
        return item
    def get(self, validation_id: str) -> Optional[InstructionValidation]:
        return self._store.get(validation_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[InstructionValidation]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
