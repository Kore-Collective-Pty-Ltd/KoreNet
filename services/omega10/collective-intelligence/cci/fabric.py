"""Collective Intelligence Fabric — digital twins + predictive ops (OMP-W011).

Aggregates the fleet cognition snapshot (and the engine's collective report)
into a unified read model:

  * **Agent digital twins** — one `AgentTwin` per agent profile, carrying only
    what the observed signals prove: load, insight count, dissent count,
    evidence grade, and a coarse twin state (ACTIVE / STRESSED / DEGRADED /
    BLIND). A twin never asserts facts the evidence does not carry.
  * **Topic signals** — per-topic aggregation across all insights and the
    consensus results, with a deterministic risk score.
  * **Predictive ops signals** — propose-only forecasts (escalation likelihood,
    quorum risk, dissent risk, capacity degradation, observability gaps).
    Every signal carries a recommendedAction for a human/runbook owner; CCI
    never executes.

Deterministic, fail-closed: an empty snapshot yields an empty fabric, never a
fabricated one.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from .config import Settings
from .models import (
    AgentProfile,
    AgentTwin,
    CollectiveReport,
    CollectiveSnapshot,
    FabricReport,
    Insight,
    PredictiveKind,
    PredictiveSignal,
    Stance,
    TopicSignal,
    TwinState,
)

# Load thresholds (activeTasks) for twin states — deliberately coarse; the
# fabric reports posture, it does not tune fleet scheduling.
_STRESSED_LOAD = 3
_DEGRADED_LOAD = 6

# Reputation floor below which an unobserved (BLIND) agent is not treated as an
# observability gap worth flagging.
_BLIND_REPUTATION_FLOOR = 0.5


def _clamp(value: float, default: float = 0.5) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, v))


def _evidence_grade(insight_count: int, mean_confidence: float) -> str:
    if insight_count <= 0:
        return "UNOBSERVED"
    if mean_confidence >= 0.8:
        return "HIGH"
    if mean_confidence >= 0.5:
        return "MEDIUM"
    return "LOW"


def _twin_state(agent: AgentProfile, insight_count: int) -> TwinState:
    if agent.active_tasks >= _DEGRADED_LOAD:
        return TwinState.DEGRADED
    if agent.active_tasks >= _STRESSED_LOAD:
        return TwinState.STRESSED
    if insight_count <= 0:
        return TwinState.BLIND
    return TwinState.ACTIVE


def build_twins(
    agents: List[AgentProfile],
    insights: List[Insight],
    settings: Settings,
) -> List[AgentTwin]:
    """One digital twin per agent, built only from observed cognition."""
    by_agent: Dict[str, List[Insight]] = defaultdict(list)
    for ins in insights:
        by_agent[ins.agent_id].append(ins)

    twins: List[AgentTwin] = []
    for agent in agents:
        mine = by_agent.get(agent.agent_id, [])
        confidences = [_clamp(i.confidence, 0.5) for i in mine]
        mean_conf = (
            round(sum(confidences) / len(confidences), 6) if confidences else 0.0
        )
        dissent = sum(1 for i in mine if i.stance == Stance.OPPOSE)
        # Twin confidence: how much observed evidence backs this posture.
        # Bounded by insight volume (saturates at 5 insights) and mean
        # confidence; zero when unobserved.
        volume = min(1.0, len(mine) / 5.0)
        twin_conf = round(_clamp(mean_conf) * volume, 6) if mine else 0.0
        # Load score saturates at the degraded threshold.
        load_score = round(
            min(1.0, agent.active_tasks / _DEGRADED_LOAD), 6
        )
        twins.append(
            AgentTwin(
                agentId=agent.agent_id,
                displayName=agent.display_name,
                tier=agent.tier,
                capabilities=list(agent.capabilities),
                reputation=_clamp(agent.reputation, settings.default_reputation),
                activeTasks=agent.active_tasks,
                state=_twin_state(agent, len(mine)),
                evidenceGrade=_evidence_grade(len(mine), mean_conf),
                insightCount=len(mine),
                dissentCount=dissent,
                loadScore=load_score,
                twinConfidence=twin_conf,
            )
        )
    twins.sort(key=lambda t: (t.agent_id))
    return twins


def _topic_stance_mix(insights: List[Insight]) -> Tuple[Stance, float, int]:
    """Dominant stance + dissent ratio for a topic's insight set."""
    counts: Dict[Stance, int] = defaultdict(int)
    for ins in insights:
        counts[ins.stance] += 1
    if not counts:
        return Stance.NEUTRAL, 0.0, 0
    dominant = max(counts.items(), key=lambda kv: (kv[1], kv[0].value))[0]
    dissent = sum(v for k, v in counts.items() if k != dominant)
    return dominant, dissent / len(insights), dissent


def build_topic_signals(
    snapshot: CollectiveSnapshot,
    report: CollectiveReport,
    settings: Settings,
) -> List[TopicSignal]:
    """Aggregate every topic across insights + consensus into one signal."""
    by_topic: Dict[str, List[Insight]] = defaultdict(list)
    for ins in snapshot.insights:
        by_topic[ins.topic.strip()].append(ins)

    consensus_by_topic: Dict[str, object] = {}
    for c in report.consensus:
        consensus_by_topic[c.topic.lower()] = c

    signals: List[TopicSignal] = []
    for topic, group in by_topic.items():
        dominant, dissent_ratio, _ = _topic_stance_mix(group)
        mean_conf = sum(_clamp(i.confidence, 0.5) for i in group) / len(group)
        consensus = consensus_by_topic.get(topic.lower())
        decisive = getattr(consensus, "decisive", None) if consensus else None
        winning = getattr(consensus, "winning_option", None) if consensus else None
        # Deterministic risk: dissent pressure + low confidence + no decisive
        # collective decision. Missing consensus counts as unresolved.
        unresolved = 0.0 if decisive else 0.3
        risk = _clamp(
            0.45 * dissent_ratio
            + 0.35 * (1.0 - mean_conf)
            + 0.20 * unresolved,
            0.0,
        )
        signals.append(
            TopicSignal(
                topic=topic,
                insightCount=len(group),
                agentCount=len({i.agent_id for i in group}),
                meanConfidence=round(mean_conf, 6),
                dominantStance=dominant,
                dissentRatio=round(dissent_ratio, 6),
                riskScore=round(risk, 6),
                decisive=decisive,
                winningOption=winning,
            )
        )

    # Topics that appear only in proposals/consensus (no insights yet) still
    # deserve a signal row so the fabric shows the coverage gap.
    seen = {s.topic.lower() for s in signals}
    for c in report.consensus:
        if c.topic.lower() in seen:
            continue
        risk = _clamp(0.4 + 0.3 * (1.0 - c.consensus_strength), 0.0)
        signals.append(
            TopicSignal(
                topic=c.topic,
                insightCount=0,
                agentCount=0,
                meanConfidence=0.0,
                dominantStance=Stance.NEUTRAL,
                dissentRatio=0.0,
                riskScore=round(risk, 6),
                decisive=c.decisive,
                winningOption=c.winning_option,
            )
        )

    signals.sort(key=lambda s: (s.risk_score, s.insight_count, s.topic), reverse=True)
    return signals


def _sig(
    kind: PredictiveKind,
    subject: str,
    forecast: str,
    confidence: float,
    evidence: List[str],
    recommended_action: str,
    horizon: str = "IMMEDIATE",
) -> PredictiveSignal:
    return PredictiveSignal(
        signalId=f"{kind.value}:{subject}",
        kind=kind,
        subject=subject,
        forecast=forecast,
        confidence=round(_clamp(confidence), 6),
        horizon=horizon,
        evidence=list(evidence),
        recommendedAction=recommended_action,
    )


def build_predictive_signals(
    snapshot: CollectiveSnapshot,
    report: CollectiveReport,
    twins: List[AgentTwin],
    settings: Settings,
) -> List[PredictiveSignal]:
    """Deterministic propose-only forecasts from observed evidence."""
    signals: List[PredictiveSignal] = []

    # 1. Non-decisive / weak collective decisions -> escalation likely.
    for c in report.consensus:
        if c.decisive:
            continue
        conf = _clamp(
            0.6 * (1.0 - c.consensus_strength) + 0.4 * (1.0 - c.quorum)
        )
        signals.append(
            _sig(
                PredictiveKind.ESCALATION_LIKELY,
                c.proposal_id,
                (
                    f"Collective decision on '{c.topic}' is likely to require "
                    f"human adjudication (strength {c.consensus_strength:.2f}, "
                    f"quorum {c.quorum:.2f})."
                ),
                conf,
                [f"proposal:{c.proposal_id}", f"topic:{c.topic}"],
                "Route to a human reviewer via the proposed escalation "
                "runbook; CCI does not act.",
            )
        )

    # 2. Quorum below floor even when decisive -> fragile mandate.
    for c in report.consensus:
        if c.quorum < settings.quorum_floor:
            signals.append(
                _sig(
                    PredictiveKind.LOW_QUORUM,
                    c.proposal_id,
                    (
                        f"Decision on '{c.topic}' rests on a thin "
                        f"reputation-weighted quorum ({c.quorum:.2f} < "
                        f"{settings.quorum_floor:.2f})."
                    ),
                    _clamp(1.0 - c.quorum / max(settings.quorum_floor, 1e-6)),
                    [f"proposal:{c.proposal_id}", f"topic:{c.topic}"],
                    "Seek broader agent participation before treating the "
                    "decision as fleet-backed.",
                )
            )

    # 3. Topics with genuine stance conflict -> dissent escalation risk.
    by_topic: Dict[str, List[Insight]] = defaultdict(list)
    for ins in snapshot.insights:
        by_topic[ins.topic.strip()].append(ins)
    for topic, group in by_topic.items():
        stances = {i.stance for i in group}
        if Stance.SUPPORT in stances and Stance.OPPOSE in stances:
            _, dissent_ratio, dissent_n = _topic_stance_mix(group)
            signals.append(
                _sig(
                    PredictiveKind.DISSENT_RISK,
                    topic,
                    (
                        f"Topic '{topic}' has active support/oppose conflict "
                        f"({dissent_n} dissenting insight(s), dissent ratio "
                        f"{dissent_ratio:.2f})."
                    ),
                    _clamp(dissent_ratio),
                    [f"topic:{topic}", f"insights:{len(group)}"],
                    "Surface the conflict to the topic owner; do not "
                    "auto-resolve.",
                )
            )

    # 4. Agent capacity degradation.
    for twin in twins:
        if twin.state == TwinState.DEGRADED:
            conf = _clamp(twin.load_score)
            signals.append(
                _sig(
                    PredictiveKind.CAPACITY_DEGRADATION,
                    twin.agent_id,
                    (
                        f"Agent '{twin.agent_id}' is at degraded load "
                        f"({twin.active_tasks} active tasks); insight quality "
                        f"may degrade."
                    ),
                    conf,
                    [f"agent:{twin.agent_id}", f"load:{twin.load_score:.2f}"],
                    "Consider throttling new assignments to this agent.",
                    horizon="T+1h",
                )
            )
        elif twin.state == TwinState.STRESSED:
            signals.append(
                _sig(
                    PredictiveKind.CAPACITY_DEGRADATION,
                    twin.agent_id,
                    (
                        f"Agent '{twin.agent_id}' is under load stress "
                        f"({twin.active_tasks} active tasks)."
                    ),
                    _clamp(twin.load_score * 0.8),
                    [f"agent:{twin.agent_id}", f"load:{twin.load_score:.2f}"],
                    "Monitor; pre-emptively shed non-critical work if load "
                    "rises.",
                    horizon="T+4h",
                )
            )

    # 5. High-reputation agents with zero observed intelligence -> blind spot.
    for twin in twins:
        if (
            twin.state == TwinState.BLIND
            and twin.reputation >= _BLIND_REPUTATION_FLOOR
        ):
            signals.append(
                _sig(
                    PredictiveKind.OBSERVABILITY_GAP,
                    twin.agent_id,
                    (
                        f"Agent '{twin.agent_id}' (reputation "
                        f"{twin.reputation:.2f}) has produced no observable "
                        f"intelligence; its twin is running blind."
                    ),
                    _clamp(twin.reputation),
                    [f"agent:{twin.agent_id}", "insights:0"],
                    "Verify the agent is reporting cognition upstream; "
                    "treat its votes as low-evidence until observed.",
                    horizon="T+24h",
                )
            )

    signals.sort(key=lambda s: (s.confidence, s.signal_id), reverse=True)
    return signals


def build_fabric(
    snapshot: CollectiveSnapshot,
    report: CollectiveReport,
    correlation_id: str,
    settings: Settings,
) -> FabricReport:
    """Compose the unified fabric read model. Read-only, deterministic."""
    twins = build_twins(snapshot.agents, snapshot.insights, settings)
    topic_signals = build_topic_signals(snapshot, report, settings)
    predictive = build_predictive_signals(snapshot, report, twins, settings)

    blind_spots = sorted(t.agent_id for t in twins if t.state == TwinState.BLIND)
    if predictive:
        overall_risk = round(
            sum(s.confidence for s in predictive) / len(predictive), 6
        )
    elif topic_signals:
        overall_risk = round(
            sum(s.risk_score for s in topic_signals) / len(topic_signals), 6
        )
    else:
        overall_risk = 0.0

    return FabricReport(
        correlationId=correlation_id,
        generatedAt=datetime.utcnow(),
        agentCount=len(snapshot.agents),
        insightCount=len(snapshot.insights),
        twins=twins,
        topicSignals=topic_signals,
        predictiveSignals=predictive,
        blindSpots=blind_spots,
        overallRisk=overall_risk,
    )
