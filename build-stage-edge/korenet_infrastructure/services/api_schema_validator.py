"""API Schema Validator - Round 19 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class SchemaDefinition:
    schema_id: str = field(default_factory=lambda: f"SCH-{uuid.uuid4().hex[:10]}")
    name: str = ""
    version: str = "1.0"
    endpoint: str = ""
    method: str = "POST"
    required_fields: List[str] = field(default_factory=list)
    field_types: Dict[str, str] = field(default_factory=dict)
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"schema_id": self.schema_id, "name": self.name, "version": self.version, "endpoint": self.endpoint, "method": self.method, "required_fields": self.required_fields, "field_types": self.field_types, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APISchemaValidator:
    """Manages api schema validator."""
    def __init__(self) -> None:
        self._store: Dict[str, SchemaDefinition] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, name: str = "", version: str = "", endpoint: str = "", method: str = "", required_fields: Optional[List] = None, field_types: Optional[Dict] = None, tenant_id: str = "") -> SchemaDefinition:
        item = SchemaDefinition(name=name, version=version, endpoint=endpoint, method=method, required_fields=required_fields or [], field_types=field_types or {}, tenant_id=tenant_id)
        self._store[item.schema_id] = item
        return item
    def get(self, schema_id: str) -> Optional[SchemaDefinition]:
        return self._store.get(schema_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[SchemaDefinition]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
