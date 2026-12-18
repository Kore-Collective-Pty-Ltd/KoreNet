#!/usr/bin/env python3
"""
KoreNation Integration for SYMBOLIC System
Advanced consensus and governance with decentralized decision making

Creator: Livinci Codex & General Benjii
Purpose: Integrate KoreNation with SYMBOLIC ecosystem for consensus operations
"""

import asyncio
import json
import logging
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import uuid
from enum import Enum
import statistics

# Import SYMBOLIC components
from ..core.quantum_hasher import QuantumResistantHasher, create_hash_context
from ..ledger.patented_ledger import PatentedLedgerSystem
from ..rollback.rollback_system import SymbolicRollbackSystem


class ProposalStatus(Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    VOTING = "voting"
    PASSED = "passed"
    REJECTED = "rejected"
    EXECUTED = "executed"
    CANCELLED = "cancelled"


class VoteType(Enum):
    FOR = "for"
    AGAINST = "against"
    ABSTAIN = "abstain"


@dataclass
class Proposal:
    """KoreNation governance proposal"""

    proposal_id: str
    proposer_id: str
    title: str
    description: str
    proposal_type: str
    voting_requirements: Dict[str, Any]
    voting_start: str
    voting_end: str
    execution_delay: int  # seconds
    status: ProposalStatus
    votes: Dict[str, Dict[str, Any]]  # voter_id -> vote_data
    symbolic_hash: str
    creation_timestamp: str
    metadata: Optional[Dict] = None


@dataclass
class Vote:
    """Individual vote record"""

    vote_id: str
    proposal_id: str
    voter_id: str
    vote_type: VoteType
    voting_power: float
    vote_data: Dict[str, Any]
    timestamp: str
    symbolic_hash: str
    verification_proof: Optional[str] = None


@dataclass
class ConsensusRound:
    """Consensus building round"""

    round_id: str
    participants: List[str]
    consensus_target: float  # required agreement percentage
    current_consensus: float
    proposals_discussed: List[str]
    decisions_made: Dict[str, Any]
    round_start: str
    round_end: Optional[str]
    status: str
    symbolic_hash: str


@dataclass
class GovernanceNode:
    """Governance participant node"""

    node_id: str
    operator_id: str
    voting_power: float
    reputation_score: float
    participation_rate: float
    last_active: str
    node_type: str  # validator, delegate, observer
    stake_amount: float
    symbolic_hash: str


class KoreNationIntegration:
    """
    KoreNation integration with SYMBOLIC ecosystem
    Provides decentralized governance and consensus mechanisms
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or self._default_config()
        self.logger = logging.getLogger("SYMBOLIC.KoreNation")

        # Initialize SYMBOLIC components
        self.quantum_hasher = QuantumResistantHasher()
        self.ledger = PatentedLedgerSystem()
        self.rollback_system = SymbolicRollbackSystem()

        # Governance storage
        self.proposals = {}
        self.votes = {}
        self.consensus_rounds = {}
        self.governance_nodes = {}

        # Consensus parameters
        self.consensus_thresholds = {
            "simple_majority": 0.51,
            "super_majority": 0.67,
            "unanimous": 1.0,
            "qualified_majority": 0.75,
        }

        # Proposal types and their requirements
        self.proposal_types = {
            "parameter_change": {
                "min_voting_power": 1000,
                "consensus_threshold": "super_majority",
                "voting_period_hours": 72,
                "execution_delay_hours": 24,
            },
            "protocol_upgrade": {
                "min_voting_power": 5000,
                "consensus_threshold": "super_majority",
                "voting_period_hours": 168,  # 1 week
                "execution_delay_hours": 48,
            },
            "emergency_action": {
                "min_voting_power": 10000,
                "consensus_threshold": "qualified_majority",
                "voting_period_hours": 24,
                "execution_delay_hours": 0,
            },
            "general_decision": {
                "min_voting_power": 100,
                "consensus_threshold": "simple_majority",
                "voting_period_hours": 48,
                "execution_delay_hours": 12,
            },
        }

        # Performance tracking
        self.governance_stats = {
            "total_proposals": 0,
            "active_proposals": 0,
            "total_votes": 0,
            "governance_nodes": 0,
            "consensus_rounds": 0,
            "average_participation": 0.0,
        }

        self.logger.info("KoreNation SYMBOLIC Integration initialized")

    def _default_config(self) -> Dict:
        """Default KoreNation configuration"""
        return {
            "min_voting_power": 100,
            "default_consensus_threshold": "simple_majority",
            "max_voting_period_hours": 168,
            "enable_delegation": True,
            "require_stake_for_voting": True,
            "reputation_system_enabled": True,
            "verification_level": "quantum_safe",
            "audit_all_decisions": True,
            "slashing_enabled": True,
            "reward_participation": True,
        }

    async def create_proposal(
        self,
        proposer_id: str,
        title: str,
        description: str,
        proposal_type: str,
        custom_requirements: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict] = None,
    ) -> Proposal:
        """
        Create a new governance proposal
        """
        try:
            self.logger.info(f"Creating proposal: {title}")

            # Validate proposal type
            if proposal_type not in self.proposal_types:
                raise ValueError(f"Invalid proposal type: {proposal_type}")

            # Check proposer has sufficient voting power
            proposer_node = self.governance_nodes.get(proposer_id)
            if not proposer_node:
                raise ValueError(f"Proposer {proposer_id} is not a governance node")

            type_requirements = self.proposal_types[proposal_type]
            if proposer_node.voting_power < type_requirements["min_voting_power"]:
                raise ValueError(f"Insufficient voting power for {proposal_type}")

            # Generate proposal ID
            proposal_id = f"PROP_{proposal_type.upper()}_{uuid.uuid4().hex[:8]}"

            # Calculate voting period
            voting_start = datetime.now(timezone.utc)
            voting_duration = custom_requirements.get(
                "voting_period_hours", type_requirements["voting_period_hours"]
            )
            voting_end = voting_start + timedelta(hours=voting_duration)

            # Set voting requirements
            voting_requirements = {
                "consensus_threshold": custom_requirements.get(
                    "consensus_threshold", type_requirements["consensus_threshold"]
                ),
                "min_participation": custom_requirements.get("min_participation", 0.1),
                "min_voting_power": type_requirements["min_voting_power"],
                "requires_stake": self.config["require_stake_for_voting"],
            }

            # Create proposal
            proposal = Proposal(
                proposal_id=proposal_id,
                proposer_id=proposer_id,
                title=title,
                description=description,
                proposal_type=proposal_type,
                voting_requirements=voting_requirements,
                voting_start=voting_start.isoformat(),
                voting_end=voting_end.isoformat(),
                execution_delay=type_requirements["execution_delay_hours"] * 3600,
                status=ProposalStatus.DRAFT,
                votes={},
                symbolic_hash="",
                creation_timestamp=datetime.now(timezone.utc).isoformat(),
                metadata=metadata,
            )

            # Generate symbolic hash
            hash_context = create_hash_context(
                operation_id=proposal_id,
                component="KoreNation",
                security_level=self.config["verification_level"],
            )

            proposal_hash_obj = self.quantum_hasher.generate_symbolic_hash(
                proposal.__dict__, hash_context
            )
            proposal.symbolic_hash = proposal_hash_obj.hash_value

            # Store proposal
            self.proposals[proposal_id] = proposal

            # Create rollback point
            if self.config["audit_all_decisions"]:
                await self.rollback_system.create_rollback_point(
                    component="KoreNation",
                    version=f"proposal_{proposal_id}_creation",
                    description=f"Proposal creation: {title}",
                    state_data=proposal.__dict__,
                )

            # Record in ledger
            await self.ledger.record_operation(
                operation_id=proposal_id,
                component="KoreNation",
                operation_type="proposal_creation",
                operation_data={
                    "proposal_id": proposal_id,
                    "proposer_id": proposer_id,
                    "title": title,
                    "proposal_type": proposal_type,
                    "voting_end": proposal.voting_end,
                    "symbolic_hash": proposal.symbolic_hash,
                },
                metadata=metadata,
            )

            self.governance_stats["total_proposals"] += 1

            self.logger.info(
                f"Created proposal {proposal_id} with hash {proposal.symbolic_hash[:16]}..."
            )
            return proposal

        except Exception as e:
            self.logger.error(f"Failed to create proposal: {str(e)}")
            raise

    async def register_governance_node(
        self,
        operator_id: str,
        node_type: str,
        stake_amount: float,
        initial_voting_power: Optional[float] = None,
    ) -> GovernanceNode:
        """
        Register a new governance node
        """
        try:
            self.logger.info(f"Registering governance node for {operator_id}")

            # Validate node type
            valid_node_types = ["validator", "delegate", "observer"]
            if node_type not in valid_node_types:
                raise ValueError(f"Invalid node type: {node_type}")

            # Calculate voting power based on stake and type
            if initial_voting_power is None:
                voting_power = self._calculate_voting_power(stake_amount, node_type)
            else:
                voting_power = initial_voting_power

            # Generate node ID
            node_id = f"NODE_{node_type.upper()}_{operator_id}_{uuid.uuid4().hex[:8]}"

            # Create governance node
            governance_node = GovernanceNode(
                node_id=node_id,
                operator_id=operator_id,
                voting_power=voting_power,
                reputation_score=1.0,  # Starting reputation
                participation_rate=0.0,
                last_active=datetime.now(timezone.utc).isoformat(),
                node_type=node_type,
                stake_amount=stake_amount,
                symbolic_hash="",
            )

            # Generate symbolic hash
            hash_context = create_hash_context(
                operation_id=node_id,
                component="KoreNation",
                security_level=self.config["verification_level"],
            )

            node_hash_obj = self.quantum_hasher.generate_symbolic_hash(
                governance_node.__dict__, hash_context
            )
            governance_node.symbolic_hash = node_hash_obj.hash_value

            # Store node
            self.governance_nodes[operator_id] = governance_node

            # Record in ledger
            await self.ledger.record_operation(
                operation_id=node_id,
                component="KoreNation",
                operation_type="node_registration",
                operation_data={
                    "node_id": node_id,
                    "operator_id": operator_id,
                    "node_type": node_type,
                    "voting_power": voting_power,
                    "stake_amount": stake_amount,
                    "symbolic_hash": governance_node.symbolic_hash,
                },
            )

            self.governance_stats["governance_nodes"] += 1

            self.logger.info(f"Registered governance node {node_id}")
            return governance_node

        except Exception as e:
            self.logger.error(f"Failed to register governance node: {str(e)}")
            raise

    def _calculate_voting_power(self, stake_amount: float, node_type: str) -> float:
        """Calculate voting power based on stake and node type"""
        try:
            # Base voting power from stake
            base_power = stake_amount * 0.1  # 10% of stake amount

            # Node type multipliers
            type_multipliers = {"validator": 1.5, "delegate": 1.2, "observer": 0.8}

            voting_power = base_power * type_multipliers.get(node_type, 1.0)

            # Apply minimum and maximum limits
            min_power = 1.0
            max_power = 100000.0

            return max(min_power, min(voting_power, max_power))

        except Exception as e:
            self.logger.error(f"Failed to calculate voting power: {str(e)}")
            return 1.0

    async def cast_vote(
        self,
        proposal_id: str,
        voter_id: str,
        vote_type: VoteType,
        vote_data: Optional[Dict[str, Any]] = None,
    ) -> Vote:
        """
        Cast a vote on a proposal
        """
        try:
            self.logger.info(f"Casting vote on proposal {proposal_id}")

            # Check proposal exists and is in voting state
            if proposal_id not in self.proposals:
                raise ValueError(f"Proposal {proposal_id} not found")

            proposal = self.proposals[proposal_id]

            # Check voting period
            current_time = datetime.now(timezone.utc)
            voting_end = datetime.fromisoformat(
                proposal.voting_end.replace("Z", "+00:00")
            )

            if current_time > voting_end:
                raise ValueError("Voting period has ended")

            # Check voter is a governance node
            if voter_id not in self.governance_nodes:
                raise ValueError(f"Voter {voter_id} is not a governance node")

            governance_node = self.governance_nodes[voter_id]

            # Check if already voted
            if voter_id in proposal.votes:
                raise ValueError(f"Voter {voter_id} has already voted on this proposal")

            # Generate vote ID
            vote_id = f"VOTE_{proposal_id}_{voter_id}_{uuid.uuid4().hex[:8]}"

            # Create vote record
            vote = Vote(
                vote_id=vote_id,
                proposal_id=proposal_id,
                voter_id=voter_id,
                vote_type=vote_type,
                voting_power=governance_node.voting_power,
                vote_data=vote_data or {},
                timestamp=datetime.now(timezone.utc).isoformat(),
                symbolic_hash="",
                verification_proof=None,
            )

            # Generate symbolic hash
            hash_context = create_hash_context(
                operation_id=vote_id,
                component="KoreNation",
                security_level=self.config["verification_level"],
            )

            vote_hash_obj = self.quantum_hasher.generate_symbolic_hash(
                vote.__dict__, hash_context
            )
            vote.symbolic_hash = vote_hash_obj.hash_value
            vote.verification_proof = vote_hash_obj.security_proof

            # Store vote
            self.votes[vote_id] = vote
            proposal.votes[voter_id] = {
                "vote_id": vote_id,
                "vote_type": vote_type.value,
                "voting_power": governance_node.voting_power,
                "timestamp": vote.timestamp,
                "symbolic_hash": vote.symbolic_hash,
            }

            # Update governance node activity
            governance_node.last_active = vote.timestamp
            governance_node.participation_rate = self._update_participation_rate(
                governance_node
            )

            # Record in ledger
            await self.ledger.record_operation(
                operation_id=vote_id,
                component="KoreNation",
                operation_type="vote_cast",
                operation_data={
                    "vote_id": vote_id,
                    "proposal_id": proposal_id,
                    "voter_id": voter_id,
                    "vote_type": vote_type.value,
                    "voting_power": governance_node.voting_power,
                    "symbolic_hash": vote.symbolic_hash,
                },
            )

            self.governance_stats["total_votes"] += 1

            # Check if proposal should be finalized
            await self._check_proposal_finalization(proposal)

            self.logger.info(f"Vote cast: {vote_id}")
            return vote

        except Exception as e:
            self.logger.error(f"Failed to cast vote: {str(e)}")
            raise

    def _update_participation_rate(self, governance_node: GovernanceNode) -> float:
        """Update participation rate for a governance node"""
        try:
            # Count recent proposals the node could have voted on
            current_time = datetime.now(timezone.utc)
            recent_proposals = [
                p
                for p in self.proposals.values()
                if (
                    current_time
                    - datetime.fromisoformat(
                        p.creation_timestamp.replace("Z", "+00:00")
                    )
                ).days
                <= 30
            ]

            # Count how many they actually voted on
            votes_cast = len(
                [
                    v
                    for v in self.votes.values()
                    if v.voter_id == governance_node.operator_id
                    and (
                        current_time
                        - datetime.fromisoformat(v.timestamp.replace("Z", "+00:00"))
                    ).days
                    <= 30
                ]
            )

            if len(recent_proposals) > 0:
                participation_rate = votes_cast / len(recent_proposals)
                return min(participation_rate, 1.0)
            else:
                return governance_node.participation_rate

        except Exception as e:
            self.logger.error(f"Failed to update participation rate: {str(e)}")
            return governance_node.participation_rate

    async def _check_proposal_finalization(self, proposal: Proposal):
        """Check if a proposal should be finalized"""
        try:
            if not proposal.votes:
                return

            # Calculate vote results
            vote_results = self._calculate_vote_results(proposal)

            # Check if consensus threshold is met
            consensus_threshold = self.consensus_thresholds.get(
                proposal.voting_requirements["consensus_threshold"],
                self.consensus_thresholds["simple_majority"],
            )

            # Check if minimum participation is met
            total_voting_power = sum(
                node.voting_power for node in self.governance_nodes.values()
            )
            participating_power = vote_results["total_voting_power"]
            participation_rate = (
                participating_power / total_voting_power
                if total_voting_power > 0
                else 0
            )

            min_participation = proposal.voting_requirements.get(
                "min_participation", 0.1
            )

            # Check voting period end
            current_time = datetime.now(timezone.utc)
            voting_end = datetime.fromisoformat(
                proposal.voting_end.replace("Z", "+00:00")
            )
            voting_ended = current_time >= voting_end

            # Determine if proposal should be finalized
            if voting_ended or (
                participation_rate >= min_participation
                and vote_results["consensus_reached"] >= consensus_threshold
            ):
                await self._finalize_proposal(proposal, vote_results)

        except Exception as e:
            self.logger.error(f"Failed to check proposal finalization: {str(e)}")

    def _calculate_vote_results(self, proposal: Proposal) -> Dict[str, Any]:
        """Calculate voting results for a proposal"""
        try:
            vote_counts = {"for": 0, "against": 0, "abstain": 0}
            voting_power_counts = {"for": 0.0, "against": 0.0, "abstain": 0.0}
            total_voting_power = 0.0

            for vote_data in proposal.votes.values():
                vote_type = vote_data["vote_type"]
                voting_power = vote_data["voting_power"]

                vote_counts[vote_type] += 1
                voting_power_counts[vote_type] += voting_power
                total_voting_power += voting_power

            # Calculate percentages
            if total_voting_power > 0:
                for_percentage = voting_power_counts["for"] / total_voting_power
                against_percentage = voting_power_counts["against"] / total_voting_power
            else:
                for_percentage = 0.0
                against_percentage = 0.0

            consensus_reached = max(for_percentage, against_percentage)

            return {
                "vote_counts": vote_counts,
                "voting_power_counts": voting_power_counts,
                "total_voting_power": total_voting_power,
                "for_percentage": for_percentage,
                "against_percentage": against_percentage,
                "consensus_reached": consensus_reached,
                "result": (
                    "passed" if for_percentage > against_percentage else "rejected"
                ),
            }

        except Exception as e:
            self.logger.error(f"Failed to calculate vote results: {str(e)}")
            return {}

    async def _finalize_proposal(
        self, proposal: Proposal, vote_results: Dict[str, Any]
    ):
        """Finalize a proposal based on vote results"""
        try:
            # Determine final status
            if vote_results["result"] == "passed":
                proposal.status = ProposalStatus.PASSED
            else:
                proposal.status = ProposalStatus.REJECTED

            # Record finalization in ledger
            await self.ledger.record_operation(
                operation_id=f"FINALIZE_{proposal.proposal_id}",
                component="KoreNation",
                operation_type="proposal_finalized",
                operation_data={
                    "proposal_id": proposal.proposal_id,
                    "final_status": proposal.status.value,
                    "vote_results": vote_results,
                    "finalization_timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

            # Schedule execution if passed
            if (
                proposal.status == ProposalStatus.PASSED
                and proposal.execution_delay > 0
            ):
                # In a real system, this would schedule execution
                self.logger.info(
                    f"Proposal {proposal.proposal_id} scheduled for execution"
                )

            self.logger.info(
                f"Proposal {proposal.proposal_id} finalized: {proposal.status.value}"
            )

        except Exception as e:
            self.logger.error(f"Failed to finalize proposal: {str(e)}")

    async def start_consensus_round(
        self,
        participants: List[str],
        consensus_target: float = 0.67,
        round_duration_hours: int = 24,
    ) -> ConsensusRound:
        """
        Start a new consensus building round
        """
        try:
            self.logger.info(
                f"Starting consensus round with {len(participants)} participants"
            )

            # Generate round ID
            round_id = f"CONSENSUS_{uuid.uuid4().hex[:8]}"

            # Create consensus round
            consensus_round = ConsensusRound(
                round_id=round_id,
                participants=participants,
                consensus_target=consensus_target,
                current_consensus=0.0,
                proposals_discussed=[],
                decisions_made={},
                round_start=datetime.now(timezone.utc).isoformat(),
                round_end=None,
                status="active",
                symbolic_hash="",
            )

            # Generate symbolic hash
            hash_context = create_hash_context(
                operation_id=round_id,
                component="KoreNation",
                security_level=self.config["verification_level"],
            )

            round_hash_obj = self.quantum_hasher.generate_symbolic_hash(
                consensus_round.__dict__, hash_context
            )
            consensus_round.symbolic_hash = round_hash_obj.hash_value

            # Store round
            self.consensus_rounds[round_id] = consensus_round

            # Record in ledger
            await self.ledger.record_operation(
                operation_id=round_id,
                component="KoreNation",
                operation_type="consensus_round_started",
                operation_data={
                    "round_id": round_id,
                    "participants": participants,
                    "consensus_target": consensus_target,
                    "symbolic_hash": consensus_round.symbolic_hash,
                },
            )

            self.governance_stats["consensus_rounds"] += 1

            self.logger.info(f"Started consensus round {round_id}")
            return consensus_round

        except Exception as e:
            self.logger.error(f"Failed to start consensus round: {str(e)}")
            raise

    async def get_proposal(self, proposal_id: str) -> Optional[Proposal]:
        """Get proposal by ID"""
        return self.proposals.get(proposal_id)

    async def get_active_proposals(self) -> List[Proposal]:
        """Get all active proposals"""
        try:
            current_time = datetime.now(timezone.utc)
            active_proposals = []

            for proposal in self.proposals.values():
                voting_end = datetime.fromisoformat(
                    proposal.voting_end.replace("Z", "+00:00")
                )
                if current_time <= voting_end and proposal.status in [
                    ProposalStatus.ACTIVE,
                    ProposalStatus.VOTING,
                ]:
                    active_proposals.append(proposal)

            return active_proposals

        except Exception as e:
            self.logger.error(f"Failed to get active proposals: {str(e)}")
            return []

    async def get_governance_node(self, operator_id: str) -> Optional[GovernanceNode]:
        """Get governance node by operator ID"""
        return self.governance_nodes.get(operator_id)

    async def calculate_governance_metrics(self) -> Dict[str, Any]:
        """Calculate governance system metrics"""
        try:
            metrics = {
                "total_proposals": len(self.proposals),
                "active_proposals": len(await self.get_active_proposals()),
                "total_votes": len(self.votes),
                "governance_nodes": len(self.governance_nodes),
                "average_participation": 0.0,
                "consensus_efficiency": 0.0,
                "decision_quality": 0.0,
            }

            if self.governance_nodes:
                participation_rates = [
                    node.participation_rate for node in self.governance_nodes.values()
                ]
                metrics["average_participation"] = statistics.mean(participation_rates)

            # Calculate consensus efficiency (simplified)
            if self.proposals:
                finalized_proposals = [
                    p
                    for p in self.proposals.values()
                    if p.status
                    in [
                        ProposalStatus.PASSED,
                        ProposalStatus.REJECTED,
                        ProposalStatus.EXECUTED,
                    ]
                ]
                metrics["consensus_efficiency"] = len(finalized_proposals) / len(
                    self.proposals
                )

            return metrics

        except Exception as e:
            self.logger.error(f"Failed to calculate governance metrics: {str(e)}")
            return {}

    async def get_status(self) -> Dict[str, Any]:
        """Get comprehensive KoreNation integration status"""
        try:
            metrics = await self.calculate_governance_metrics()

            return {
                "component": "KoreNationIntegration",
                "status": "operational",
                "version": "2.1.0",
                "statistics": self.governance_stats,
                "metrics": metrics,
                "configuration": self.config,
                "consensus_thresholds": self.consensus_thresholds,
                "proposal_types": list(self.proposal_types.keys()),
                "active_governance_nodes": len(self.governance_nodes),
                "capabilities": [
                    "proposal_creation",
                    "decentralized_voting",
                    "consensus_building",
                    "governance_node_management",
                    "reputation_tracking",
                    "symbolic_tracking",
                    "ledger_integration",
                    "rollback_support",
                ],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            return {
                "component": "KoreNationIntegration",
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }


async def main():
    """Test KoreNation integration"""
    korenation_integration = KoreNationIntegration()

    print("Testing KoreNation SYMBOLIC Integration:")

    # Register governance nodes
    validator_node = await korenation_integration.register_governance_node(
        operator_id="validator_001", node_type="validator", stake_amount=50000.0
    )

    delegate_node = await korenation_integration.register_governance_node(
        operator_id="delegate_001", node_type="delegate", stake_amount=25000.0
    )

    print(f"  Registered Validator: {validator_node.node_id}")
    print(f"    Voting Power: {validator_node.voting_power}")
    print(f"    Hash: {validator_node.symbolic_hash[:16]}...")

    print(f"  Registered Delegate: {delegate_node.node_id}")
    print(f"    Voting Power: {delegate_node.voting_power}")
    print(f"    Hash: {delegate_node.symbolic_hash[:16]}...")

    # Create a proposal
    proposal = await korenation_integration.create_proposal(
        proposer_id="validator_001",
        title="Increase Block Size Limit",
        description="Proposal to increase the maximum block size from 1MB to 2MB",
        proposal_type="parameter_change",
        metadata={"category": "protocol_parameter", "urgency": "medium"},
    )

    print(f"\n  Created Proposal: {proposal.proposal_id}")
    print(f"    Title: {proposal.title}")
    print(f"    Type: {proposal.proposal_type}")
    print(f"    Status: {proposal.status.value}")
    print(f"    Hash: {proposal.symbolic_hash[:16]}...")

    # Cast votes
    validator_vote = await korenation_integration.cast_vote(
        proposal_id=proposal.proposal_id,
        voter_id="validator_001",
        vote_type=VoteType.FOR,
        vote_data={"reasoning": "Will improve transaction throughput"},
    )

    delegate_vote = await korenation_integration.cast_vote(
        proposal_id=proposal.proposal_id,
        voter_id="delegate_001",
        vote_type=VoteType.FOR,
        vote_data={"reasoning": "Necessary for network scaling"},
    )

    print(f"\n  Validator Vote: {validator_vote.vote_id}")
    print(f"    Type: {validator_vote.vote_type.value}")
    print(f"    Power: {validator_vote.voting_power}")
    print(f"    Hash: {validator_vote.symbolic_hash[:16]}...")

    print(f"  Delegate Vote: {delegate_vote.vote_id}")
    print(f"    Type: {delegate_vote.vote_type.value}")
    print(f"    Power: {delegate_vote.voting_power}")

    # Start consensus round
    consensus_round = await korenation_integration.start_consensus_round(
        participants=["validator_001", "delegate_001"], consensus_target=0.67
    )

    print(f"\n  Consensus Round: {consensus_round.round_id}")
    print(f"    Participants: {len(consensus_round.participants)}")
    print(f"    Target: {consensus_round.consensus_target}")
    print(f"    Hash: {consensus_round.symbolic_hash[:16]}...")

    # Get metrics
    metrics = await korenation_integration.calculate_governance_metrics()
    print(f"\n  Governance Metrics:")
    print(f"    Total Proposals: {metrics['total_proposals']}")
    print(f"    Total Votes: {metrics['total_votes']}")
    print(f"    Average Participation: {metrics['average_participation']:.2%}")
    print(f"    Consensus Efficiency: {metrics['consensus_efficiency']:.2%}")

    # Get status
    status = await korenation_integration.get_status()
    print(f"\n  KoreNation Integration Status:")
    print(f"    Status: {status['status']}")
    print(f"    Governance Nodes: {status['active_governance_nodes']}")
    print(f"    Proposal Types: {len(status['proposal_types'])}")


if __name__ == "__main__":
    asyncio.run(main())
