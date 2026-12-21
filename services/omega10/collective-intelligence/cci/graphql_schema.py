"""Strawberry GraphQL schema for CCI (lazy-imported by app.py).

Kept isolated so a strawberry/pydantic environment skew never breaks the core
REST service or the test suite — app.py imports this module inside a try/except.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import CollectiveEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class OptionScoreType:
    option: str
    weighted_score: float
    raw_votes: int
    supporting_agents: List[str]


@strawberry.type
class ConsensusType:
    proposal_id: str
    topic: str
    winning_option: Optional[str]
    consensus_strength: float
    quorum: float
    decisive: bool
    dissenting_agents: List[str]
    options: List[OptionScoreType]


@strawberry.type
class ClusterType:
    topic: str
    size: int
    mean_confidence: float
    dominant_stance: str
    agent_ids: List[str]
    synthesized_statement: str


@strawberry.type
class RecommendationType:
    topic: str
    recommendation: str
    confidence: float
    supporting_agents: List[str]
    dissenting_agents: List[str]


@strawberry.type
class ReportType:
    correlation_id: str
    overall_confidence: float
    consensus: List[ConsensusType]
    clusters: List[ClusterType]
    recommendations: List[RecommendationType]


@strawberry.type
class Query:
    @strawberry.field
    async def collective_report(
        self, capabilities: Optional[List[str]] = None
    ) -> ReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = CollectiveEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id, capabilities)
        return ReportType(
            correlation_id=report.correlation_id,
            overall_confidence=report.overall_confidence,
            consensus=[
                ConsensusType(
                    proposal_id=c.proposal_id,
                    topic=c.topic,
                    winning_option=c.winning_option,
                    consensus_strength=c.consensus_strength,
                    quorum=c.quorum,
                    decisive=c.decisive,
                    dissenting_agents=c.dissenting_agents,
                    options=[
                        OptionScoreType(
                            option=o.option,
                            weighted_score=o.weighted_score,
                            raw_votes=o.raw_votes,
                            supporting_agents=o.supporting_agents,
                        )
                        for o in c.options
                    ],
                )
                for c in report.consensus
            ],
            clusters=[
                ClusterType(
                    topic=cl.topic,
                    size=cl.size,
                    mean_confidence=cl.mean_confidence,
                    dominant_stance=cl.dominant_stance.value,
                    agent_ids=cl.agent_ids,
                    synthesized_statement=cl.synthesized_statement,
                )
                for cl in report.clusters
            ],
            recommendations=[
                RecommendationType(
                    topic=r.topic,
                    recommendation=r.recommendation,
                    confidence=r.confidence,
                    supporting_agents=r.supporting_agents,
                    dissenting_agents=r.dissenting_agents,
                )
                for r in report.recommendations
            ],
        )


schema = strawberry.Schema(query=Query)
