"""Domain models for the Enterprise Knowledge Graph.

A property graph of KoreNet operational/business entities. Nodes carry a
canonical id, a type, a display name, free-form labels/properties, and
provenance. Edges are typed, directed, weighted relationships. Query outputs
(neighbourhoods, paths, subgraphs, search, resolution) are LICK-signable.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class NodeType(str, Enum):
    SERVICE = "SERVICE"
    CORRIDOR = "CORRIDOR"
    BANK = "BANK"
    AGENT = "AGENT"
    SETTLEMENT = "SETTLEMENT"
    INCIDENT = "INCIDENT"
    TOPIC = "TOPIC"
    NODE = "NODE"  # infrastructure node (k8s)
    CURRENCY = "CURRENCY"
    RUNBOOK = "RUNBOOK"
    UNKNOWN = "UNKNOWN"


class EdgeType(str, Enum):
    DEPENDS_ON = "DEPENDS_ON"
    ROUTES_THROUGH = "ROUTES_THROUGH"
    SETTLES_IN = "SETTLES_IN"
    OPERATED_BY = "OPERATED_BY"
    AFFECTED_BY = "AFFECTED_BY"
    PUBLISHES_TO = "PUBLISHES_TO"
    CONSUMES_FROM = "CONSUMES_FROM"
    RUNS_ON = "RUNS_ON"
    DENOMINATED_IN = "DENOMINATED_IN"
    REMEDIATED_BY = "REMEDIATED_BY"
    RELATED_TO = "RELATED_TO"


class Node(_Base):
    id: str  # canonical id, e.g. "service:payment-api"
    type: NodeType = NodeType.UNKNOWN
    name: str = ""
    labels: List[str] = Field(default_factory=list)
    properties: Dict[str, Any] = Field(default_factory=dict)
    source: str = "projection"
    updated_at: datetime = Field(default_factory=datetime.utcnow, alias="updatedAt")


class Edge(_Base):
    id: str  # canonical id: "<type>:<source>-><target>"
    type: EdgeType = EdgeType.RELATED_TO
    source_id: str = Field(alias="sourceId")
    target_id: str = Field(alias="targetId")
    weight: float = 1.0
    properties: Dict[str, Any] = Field(default_factory=dict)


class GraphSnapshot(_Base):
    """Caller-supplied or projected set of nodes + edges to ingest."""

    nodes: List[Node] = Field(default_factory=list)
    edges: List[Edge] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Query results
# --------------------------------------------------------------------------
class Neighborhood(_Base):
    node: Node
    inbound: List[Edge] = Field(default_factory=list)
    outbound: List[Edge] = Field(default_factory=list)
    neighbors: List[Node] = Field(default_factory=list)


class PathResult(_Base):
    found: bool
    length: int
    nodes: List[str] = Field(default_factory=list)  # ordered node ids
    edges: List[Edge] = Field(default_factory=list)


class Subgraph(_Base):
    nodes: List[Node] = Field(default_factory=list)
    edges: List[Edge] = Field(default_factory=list)
    truncated: bool = False


class SearchHit(_Base):
    node: Node
    score: float
    matched_on: List[str] = Field(default_factory=list, alias="matchedOn")


class SearchResult(_Base):
    query: str
    hits: List[SearchHit] = Field(default_factory=list)


class ResolutionPair(_Base):
    canonical_id: str = Field(alias="canonicalId")
    duplicate_id: str = Field(alias="duplicateId")
    similarity: float
    reason: str


class ResolutionResult(_Base):
    merged: List[ResolutionPair] = Field(default_factory=list)
    candidates: List[ResolutionPair] = Field(default_factory=list)


class GraphStats(_Base):
    node_count: int = Field(alias="nodeCount")
    edge_count: int = Field(alias="edgeCount")
    nodes_by_type: Dict[str, int] = Field(default_factory=dict, alias="nodesByType")
    edges_by_type: Dict[str, int] = Field(default_factory=dict, alias="edgesByType")


class SignedResult(_Base):
    """Envelope wrapping any query result with correlation + LICK signature."""

    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    kind: str
    result: Dict[str, Any]
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
