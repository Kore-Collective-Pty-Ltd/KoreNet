"""Collective Intelligence engine — orchestrates the read-only cognition pipeline.

Given a fleet cognition snapshot, the engine computes consensus for each
proposal, clusters insights, builds capability routes, synthesises collective
recommendations, and PROPOSES (never executes) escalation/assignment runbooks.
Every authoritative report is LICK-signed and emitted as an event.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from .clustering import cluster_insights
from .config import Settings
from .consensus import compute_consensus
from .models import (
    CollectiveRecommendation,
    CollectiveReport,
    CollectiveSnapshot,
    ConsensusResult,
    InsightCluster,
)
from .routing import route_capability
from .runbooks import build_proposals
from .security import LickSigner


def _synthesise_recommendation(
    consensus: ConsensusResult, cluster: Optional[InsightCluster]
) -> CollectiveRecommendation:
    if consensus.decisive and consensus.winning_option:
        rec = (
            f"Fleet consensus favours '{consensus.winning_option}' for "
            f"'{consensus.topic}'."
        )
        confidence = round(
            min(1.0, 0.5 * consensus.consensus_strength + 0.5 * consensus.quorum), 6
        )
    else:
        rec = (
            f"No decisive fleet consensus on '{consensus.topic}'; escalate for "
            f"human adjudication."
        )
        confidence = round(consensus.consensus_strength * consensus.quorum, 6)

    supporting: List[str] = []
    if consensus.winning_option:
        for opt in consensus.options:
            if opt.option == consensus.winning_option:
                supporting = list(opt.supporting_agents)
                break
    if cluster is not None:
        for agent in cluster.agent_ids:
            if agent not in supporting and agent not in consensus.dissenting_agents:
                supporting.append(agent)

    return CollectiveRecommendation(
        topic=consensus.topic,
        recommendation=rec,
        confidence=confidence,
        supportingAgents=sorted(set(supporting)),
        dissentingAgents=list(consensus.dissenting_agents),
    )


class CollectiveEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self,
        snapshot: CollectiveSnapshot,
        correlation_id: str,
        capabilities: Optional[List[str]] = None,
    ) -> CollectiveReport:
        # 1. Consensus per proposal.
        consensus: List[ConsensusResult] = [
            compute_consensus(
                proposal,
                snapshot.votes,
                snapshot.insights,
                snapshot.agents,
                self._settings,
            )
            for proposal in snapshot.proposals
        ]

        # 2. Insight clusters.
        clusters = cluster_insights(snapshot.insights, snapshot.agents, self._settings)
        cluster_by_topic: Dict[str, InsightCluster] = {
            c.topic.lower(): c for c in clusters
        }

        # 3. Capability routes (only if capabilities were requested).
        routes = []
        for cap in capabilities or []:
            routes.append(route_capability(cap, snapshot.agents, self._settings))

        # 4. Recommendations (one per proposal topic).
        recommendations = [
            _synthesise_recommendation(c, cluster_by_topic.get(c.topic.lower()))
            for c in consensus
        ]

        # 5. Propose-only runbooks.
        proposals = build_proposals(consensus, routes, correlation_id)

        # 6. Overall confidence.
        if recommendations:
            overall = round(
                sum(r.confidence for r in recommendations) / len(recommendations), 6
            )
        elif clusters:
            overall = round(sum(c.mean_confidence for c in clusters) / len(clusters), 6)
        else:
            overall = 0.0

        report = CollectiveReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            overallConfidence=overall,
            consensus=consensus,
            clusters=clusters,
            routes=routes,
            recommendations=recommendations,
            proposals=proposals,
        )

        # 7. LICK-sign the authoritative payload.
        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
