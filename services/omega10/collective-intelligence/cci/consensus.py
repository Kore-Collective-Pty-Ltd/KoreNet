"""Reputation-weighted consensus / quorum computation.

Deterministic and explainable: each option's score is the sum of contributing
agents' reputation-weighted vote confidences, plus reputation-weighted support
from insights whose statement matches the option. Consensus strength is the
normalised margin between the top two options; quorum is the reputation-weighted
share of the fleet that participated.
"""

from __future__ import annotations

from typing import Dict, List

from .config import Settings
from .models import (
    AgentProfile,
    ConsensusResult,
    Insight,
    OptionScore,
    Proposal,
    Stance,
    Vote,
)


def _reputation_map(agents: List[AgentProfile], default: float) -> Dict[str, float]:
    return {a.agent_id: _clamp(a.reputation, default) for a in agents}


def _clamp(value: float, default: float) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    if v < 0.0:
        return 0.0
    if v > 1.0:
        return 1.0
    return v


def compute_consensus(
    proposal: Proposal,
    votes: List[Vote],
    insights: List[Insight],
    agents: List[AgentProfile],
    settings: Settings,
) -> ConsensusResult:
    rep = _reputation_map(agents, settings.default_reputation)
    default_rep = settings.default_reputation
    total_fleet_rep = sum(rep.values()) or 1.0

    options = proposal.options or []
    scores: Dict[str, float] = {opt: 0.0 for opt in options}
    supporters: Dict[str, List[str]] = {opt: [] for opt in options}
    raw_votes: Dict[str, int] = {opt: 0 for opt in options}

    participating_rep = 0.0
    seen_agents = set()

    # Votes: reputation * vote-confidence.
    for vote in votes:
        if vote.proposal_id != proposal.id:
            continue
        if vote.option not in scores:
            # Unknown option — allow dynamic options but track it.
            scores[vote.option] = 0.0
            supporters.setdefault(vote.option, [])
            raw_votes.setdefault(vote.option, 0)
        agent_rep = rep.get(vote.agent_id, default_rep)
        weight = agent_rep * _clamp(vote.confidence, 1.0)
        scores[vote.option] += weight
        raw_votes[vote.option] += 1
        if vote.agent_id not in supporters[vote.option]:
            supporters[vote.option].append(vote.agent_id)
        if vote.agent_id not in seen_agents:
            seen_agents.add(vote.agent_id)
            participating_rep += agent_rep

    # Insights that support an option reinforce it (half-weight vs a vote).
    topic_lower = proposal.topic.lower()
    for ins in insights:
        if ins.topic.lower() != topic_lower:
            continue
        if ins.stance == Stance.OPPOSE:
            continue
        statement = ins.statement.lower()
        for opt in list(scores.keys()):
            if opt.lower() in statement:
                agent_rep = rep.get(ins.agent_id, default_rep)
                scores[opt] += 0.5 * agent_rep * _clamp(ins.confidence, 0.5)
                if ins.agent_id not in supporters[opt]:
                    supporters[opt].append(ins.agent_id)

    option_scores = [
        OptionScore(
            option=opt,
            weighted_score=round(scores[opt], 6),
            raw_votes=raw_votes.get(opt, 0),
            supporting_agents=sorted(supporters.get(opt, [])),
        )
        for opt in scores
    ]
    option_scores.sort(key=lambda o: (o.weighted_score, o.option), reverse=True)

    total_score = sum(o.weighted_score for o in option_scores) or 0.0
    winning = option_scores[0].option if option_scores and total_score > 0 else None

    # Consensus strength = normalised margin between top-1 and top-2.
    if len(option_scores) >= 2 and total_score > 0:
        strength = (
            option_scores[0].weighted_score - option_scores[1].weighted_score
        ) / total_score
    elif total_score > 0:
        strength = 1.0
    else:
        strength = 0.0
    strength = max(0.0, min(1.0, strength))

    quorum = max(0.0, min(1.0, participating_rep / total_fleet_rep))

    decisive = (
        winning is not None
        and quorum >= settings.quorum_floor
        and strength >= settings.consensus_floor
    )

    dissenting: List[str] = []
    if winning is not None:
        for opt in scores:
            if opt == winning:
                continue
            for agent in supporters.get(opt, []):
                if agent not in dissenting:
                    dissenting.append(agent)

    return ConsensusResult(
        proposalId=proposal.id,
        topic=proposal.topic,
        options=option_scores,
        winningOption=winning,
        consensusStrength=round(strength, 6),
        quorum=round(quorum, 6),
        decisive=decisive,
        dissentingAgents=sorted(dissenting),
    )
