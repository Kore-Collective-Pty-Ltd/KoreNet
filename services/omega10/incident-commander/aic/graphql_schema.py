"""Optional read-only GraphQL schema (Strawberry).

Imported lazily by app.py so the core REST service runs even when strawberry is
unavailable. Exposes incident correlation as a read-only query; there are no
mutations (AIC never executes state changes).
"""

from __future__ import annotations

import json
from typing import List

import strawberry

from .config import get_settings
from .engine import IncidentEngine
from .models import SignalBatch
from .security import LickSigner, new_correlation_id


@strawberry.type
class EscalationType:
    role: str
    channel: str
    reason: str
    severity: str


@strawberry.type
class IncidentType:
    incident_id: str
    title: str
    state: str
    severity: str
    category: str
    commander_role: str
    affected_services: List[str]
    signal_count: int
    value_at_risk: str
    root_cause_summary: str
    escalations: List[EscalationType]


@strawberry.type
class IncidentReportType:
    correlation_id: str
    generated_at: str
    open_count: int
    sev1_count: int
    total_value_at_risk: str
    incidents: List[IncidentType]


@strawberry.type
class Query:
    @strawberry.field
    async def health(self) -> str:
        return "ok"

    @strawberry.field
    async def analyze(self, batch_json: str) -> IncidentReportType:
        settings = get_settings()
        engine = IncidentEngine(settings, LickSigner(settings))
        batch = SignalBatch.model_validate(json.loads(batch_json))
        report = engine.analyze(batch, new_correlation_id())
        return IncidentReportType(
            correlation_id=report.correlation_id,
            generated_at=report.generated_at.isoformat(),
            open_count=report.open_count,
            sev1_count=report.sev1_count,
            total_value_at_risk=str(report.total_value_at_risk),
            incidents=[
                IncidentType(
                    incident_id=inc.incident_id,
                    title=inc.title,
                    state=inc.state.value,
                    severity=inc.severity.value,
                    category=inc.category.value,
                    commander_role=inc.commander_role,
                    affected_services=inc.affected_services,
                    signal_count=inc.signal_count,
                    value_at_risk=str(inc.value_at_risk),
                    root_cause_summary=inc.root_cause_summary,
                    escalations=[
                        EscalationType(
                            role=e.role,
                            channel=e.channel,
                            reason=e.reason,
                            severity=e.severity.value,
                        )
                        for e in inc.escalations
                    ],
                )
                for inc in report.incidents
            ],
        )


schema = strawberry.Schema(query=Query)

__all__: List[str] = ["schema", "Query"]
