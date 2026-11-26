# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Payment Flow Visualizer - Round 14 Feature 5.
Visual representation of payment lifecycle stages.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class FlowStage(Enum):
    INITIATED = "INITIATED"
    VALIDATED = "VALIDATED"
    SCREENED = "SCREENED"
    ROUTED = "ROUTED"
    SUBMITTED = "SUBMITTED"
    ACCEPTED = "ACCEPTED"
    SETTLED = "SETTLED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

@dataclass
class FlowNode:
    stage: FlowStage = FlowStage.INITIATED
    entered_at: str = ""
    exited_at: str = ""
    duration_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    status: str = "PENDING"

@dataclass
class PaymentFlow:
    flow_id: str = field(default_factory=lambda: f"FLW-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    nodes: List[FlowNode] = field(default_factory=list)
    current_stage: FlowStage = FlowStage.INITIATED
    total_duration_ms: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"flow_id": self.flow_id, "kore_id": self.kore_id, "current_stage": self.current_stage.value, "stages_completed": sum(1 for n in self.nodes if n.status == "COMPLETED"), "total_stages": len(self.nodes), "total_duration_ms": round(self.total_duration_ms, 2), "created_at": self.created_at}

class PaymentFlowVisualizer:
    """Visual representation of payment lifecycle."""
    def __init__(self) -> None:
        self._flows: Dict[str, PaymentFlow] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_flow(self, kore_id: str) -> PaymentFlow:
        flow = PaymentFlow(kore_id=kore_id)
        for stage in FlowStage:
            flow.nodes.append(FlowNode(stage=stage))
        flow.nodes[0].status = "ACTIVE"
        flow.nodes[0].entered_at = datetime.now(timezone.utc).isoformat()
        self._flows[flow.flow_id] = flow
        return flow

    def advance_stage(self, flow_id: str, duration_ms: float = 0.0, metadata: Optional[Dict[str, Any]] = None) -> PaymentFlow:
        if flow_id not in self._flows: raise ValueError(f"Flow {flow_id} not found")
        flow = self._flows[flow_id]
        now = datetime.now(timezone.utc).isoformat()
        for i, node in enumerate(flow.nodes):
            if node.status == "ACTIVE":
                node.status = "NOT_EVIDENCED"
                node.exited_at = now
                node.duration_ms = duration_ms
                node.metadata = metadata or {}
                flow.total_duration_ms += duration_ms
                if i + 1 < len(flow.nodes):
                    flow.nodes[i + 1].status = "ACTIVE"
                    flow.nodes[i + 1].entered_at = now
                    flow.current_stage = flow.nodes[i + 1].stage
                break
        return flow

    def fail_flow(self, flow_id: str, reason: str = "") -> PaymentFlow:
        if flow_id not in self._flows: raise ValueError(f"Flow {flow_id} not found")
        flow = self._flows[flow_id]
        flow.current_stage = FlowStage.FAILED
        for node in flow.nodes:
            if node.status == "ACTIVE":
                node.status = "FAILED"
                node.metadata["failure_reason"] = reason
                break
        return flow

    def get_flow(self, flow_id: str) -> Optional[PaymentFlow]:
        return self._flows.get(flow_id)

    def get_flow_by_kore_id(self, kore_id: str) -> Optional[PaymentFlow]:
        return next((f for f in self._flows.values() if f.kore_id == kore_id), None)

    def list_flows(self, stage: Optional[str] = None, limit: int = 100) -> List[PaymentFlow]:
        flows = list(self._flows.values())
        if stage:
            try:
                s = FlowStage(stage)
                flows = [f for f in flows if f.current_stage == s]
            except ValueError: pass
        return sorted(flows, key=lambda f: f.created_at, reverse=True)[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        all_f = list(self._flows.values())
        stage_counts: Dict[str, int] = {}
        for f in all_f:
            stage_counts[f.current_stage.value] = stage_counts.get(f.current_stage.value, 0) + 1
        return {"total_flows": len(all_f), "stage_distribution": stage_counts, "avg_duration_ms": round(sum(f.total_duration_ms for f in all_f) / max(len(all_f), 1), 2), "initialized_at": self._initialized_at}
