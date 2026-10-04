"""
Incident Manager - Round 13 Feature 8.
Incident creation, escalation, resolution with postmortems.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class IncidentSeverity(Enum):
    SEV1 = "SEV1"
    SEV2 = "SEV2"
    SEV3 = "SEV3"
    SEV4 = "SEV4"

class IncidentStatus(Enum):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    MITIGATED = "MITIGATED"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"

@dataclass
class IncidentUpdate:
    update_id: str = field(default_factory=lambda: f"INU-{uuid.uuid4().hex[:10]}")
    message: str = ""
    author: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class Incident:
    incident_id: str = field(default_factory=lambda: f"INC-{uuid.uuid4().hex[:10]}")
    title: str = ""
    description: str = ""
    severity: IncidentSeverity = IncidentSeverity.SEV3
    status: IncidentStatus = IncidentStatus.OPEN
    assignee: str = ""
    updates: List[IncidentUpdate] = field(default_factory=list)
    affected_services: List[str] = field(default_factory=list)
    root_cause: str = ""
    resolution: str = ""
    postmortem: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    resolved_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"incident_id": self.incident_id, "title": self.title, "severity": self.severity.value, "status": self.status.value, "assignee": self.assignee, "affected_services": self.affected_services, "updates": len(self.updates), "root_cause": self.root_cause, "resolution": self.resolution, "created_at": self.created_at, "resolved_at": self.resolved_at}

class IncidentManager:
    """Incident creation, escalation, resolution tracking."""
    def __init__(self) -> None:
        self._incidents: Dict[str, Incident] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_incident(self, title: str, description: str = "", severity: str = "SEV3", assignee: str = "", affected_services: Optional[List[str]] = None) -> Incident:
        incident = Incident(title=title, description=description, severity=IncidentSeverity(severity), assignee=assignee, affected_services=affected_services or [])
        self._incidents[incident.incident_id] = incident
        return incident

    def update_incident(self, incident_id: str, message: str, author: str = "", status: Optional[str] = None) -> Incident:
        if incident_id not in self._incidents: raise ValueError(f"Incident {incident_id} not found")
        incident = self._incidents[incident_id]
        incident.updates.append(IncidentUpdate(message=message, author=author))
        if status: incident.status = IncidentStatus(status)
        return incident

    def resolve_incident(self, incident_id: str, resolution: str, root_cause: str = "") -> Incident:
        if incident_id not in self._incidents: raise ValueError(f"Incident {incident_id} not found")
        incident = self._incidents[incident_id]
        incident.status = IncidentStatus.RESOLVED
        incident.resolution = resolution
        incident.root_cause = root_cause
        incident.resolved_at = datetime.now(timezone.utc).isoformat()
        return incident

    def add_postmortem(self, incident_id: str, postmortem: str) -> Incident:
        if incident_id not in self._incidents: raise ValueError(f"Incident {incident_id} not found")
        self._incidents[incident_id].postmortem = postmortem
        self._incidents[incident_id].status = IncidentStatus.CLOSED
        return self._incidents[incident_id]

    def get_incident(self, incident_id: str) -> Optional[Incident]:
        return self._incidents.get(incident_id)

    def list_incidents(self, status: Optional[str] = None, severity: Optional[str] = None) -> List[Incident]:
        incidents = list(self._incidents.values())
        if status:
            try:
                s = IncidentStatus(status)
                incidents = [i for i in incidents if i.status == s]
            except ValueError: pass
        if severity:
            try:
                sv = IncidentSeverity(severity)
                incidents = [i for i in incidents if i.severity == sv]
            except ValueError: pass
        return sorted(incidents, key=lambda i: i.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_i = list(self._incidents.values())
        return {"total_incidents": len(all_i), "open": sum(1 for i in all_i if i.status == IncidentStatus.OPEN), "investigating": sum(1 for i in all_i if i.status == IncidentStatus.INVESTIGATING), "resolved": sum(1 for i in all_i if i.status == IncidentStatus.RESOLVED), "closed": sum(1 for i in all_i if i.status == IncidentStatus.CLOSED), "sev1_count": sum(1 for i in all_i if i.severity == IncidentSeverity.SEV1), "initialized_at": self._initialized_at}
