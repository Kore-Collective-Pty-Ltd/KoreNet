"""Payment Template Manager - Round 18 Feature 1."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PaymentTemplate:
    template_id: str = field(default_factory=lambda: f"TPL-{uuid.uuid4().hex[:10]}")
    name: str = ""
    description: str = ""
    rail: str = "EFT"
    amount_zar: float = 0.0
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    beneficiary_bic: str = ""
    tenant_id: str = ""
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    use_count: int = 0
    status: str = "ACTIVE"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"template_id": self.template_id, "name": self.name, "rail": self.rail, "amount_zar": self.amount_zar, "beneficiary_name": self.beneficiary_name, "beneficiary_account": self.beneficiary_account, "status": self.status, "use_count": self.use_count, "tags": self.tags, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentTemplateManager:
    def __init__(self) -> None:
        self._templates: Dict[str, PaymentTemplate] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create_template(self, name: str, rail: str = "EFT", amount_zar: float = 0.0, beneficiary_name: str = "", beneficiary_account: str = "", beneficiary_bic: str = "", tenant_id: str = "", description: str = "", tags: Optional[List[str]] = None) -> PaymentTemplate:
        tpl = PaymentTemplate(name=name, description=description, rail=rail, amount_zar=amount_zar, beneficiary_name=beneficiary_name, beneficiary_account=beneficiary_account, beneficiary_bic=beneficiary_bic, tenant_id=tenant_id, tags=tags or [])
        self._templates[tpl.template_id] = tpl
        return tpl
    def get_template(self, template_id: str) -> Optional[PaymentTemplate]:
        return self._templates.get(template_id)
    def list_templates(self, tenant_id: Optional[str] = None, status: Optional[str] = None) -> List[PaymentTemplate]:
        templates = list(self._templates.values())
        if tenant_id: templates = [t for t in templates if t.tenant_id == tenant_id]
        if status: templates = [t for t in templates if t.status == status]
        return sorted(templates, key=lambda t: t.created_at, reverse=True)
    def use_template(self, template_id: str) -> PaymentTemplate:
        if template_id not in self._templates: raise ValueError(f"Template {template_id} not found")
        tpl = self._templates[template_id]
        if tpl.status != "ACTIVE": raise ValueError(f"Template {template_id} is {tpl.status}")
        tpl.use_count += 1
        tpl.updated_at = datetime.now(timezone.utc).isoformat()
        return tpl
    def deactivate_template(self, template_id: str) -> PaymentTemplate:
        if template_id not in self._templates: raise ValueError(f"Template {template_id} not found")
        tpl = self._templates[template_id]
        tpl.status = "INACTIVE"
        tpl.updated_at = datetime.now(timezone.utc).isoformat()
        return tpl
    def create(self, name: str = "", rail: str = "EFT", amount_zar: float = 0.0, beneficiary_name: str = "", beneficiary_account: str = "", beneficiary_bic: str = "", tenant_id: str = "", description: str = "", tags: Optional[List[str]] = None) -> PaymentTemplate:
        return self.create_template(name=name, rail=rail, amount_zar=amount_zar, beneficiary_name=beneficiary_name, beneficiary_account=beneficiary_account, beneficiary_bic=beneficiary_bic, tenant_id=tenant_id, description=description, tags=tags)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PaymentTemplate]:
        return self.list_templates(tenant_id=tenant_id)
    def get_dashboard(self) -> Dict[str, Any]:
        ts = list(self._templates.values())
        return {"total_templates": len(ts), "active": sum(1 for t in ts if t.status == "ACTIVE"), "inactive": sum(1 for t in ts if t.status == "INACTIVE"), "total_uses": sum(t.use_count for t in ts), "initialized_at": self._initialized_at}
