"""Unit tests for the sovereign-domain integration orchestrators.

Covers the three modules that close the GlobalPipelines ``smart_contracts``,
``kcm1`` and ``ml_feedback`` gaps. No live services are required: the VectorMesh
runs in ephemeral mode and the KoreChain transport is injected.
"""

from __future__ import annotations

import asyncio

import pytest

from korenet_infrastructure.services.ai_ml_pipeline_orchestrator import (
    AiMlPipelineOrchestrator,
)
from korenet_infrastructure.services.kcm1_launch_orchestrator import (
    SEQUENCE,
    Kcm1LaunchOrchestrator,
)
from korenet_infrastructure.services.smart_contract_orchestrator import (
    RUNBOOK_DEPLOY,
    RUNBOOK_EXECUTE,
    SmartContractOrchestrator,
)


def _healthy_kcm1_state() -> dict:
    return {
        "security": {"mtlsEnabled": True, "secretsFromKeyVault": True},
        "infrastructure": {"services": {"settlement": True, "vault": True}},
        "eventbus": {
            "topics": [
                "korenet-payment-errors",
                "korenet-settlement-errors",
                "korenet-compliance-errors",
                "korenet-infrastructure-errors",
                "korenet-vault-errors",
            ]
        },
        "vaults": {
            "classes": [
                "M1",
                "M2",
                "M3",
                "M4",
                "LOCKED",
                "SETTLEMENT",
                "FX_POOL",
                "RISK_RESERVE",
                "PREFUND",
            ],
            "userFundsSegregated": True,
            "sanctionedBridge": "SANCTIONED_BRIDGE",
            "crossClassPaths": ["SANCTIONED_BRIDGE"],
        },
        "treasury": {"routerDeterministic": True, "routerFailClosed": True},
        "crypto": {
            "walletsReady": True,
            "listenersReady": True,
            "amlReady": True,
            "priceFeedsReady": True,
            "settlementDestination": "WALLET",
        },
        "cards": {
            "issuingReady": True,
            "fundingPath": "CONVERT_THEN_LOAD",
            "directCryptoFundingBlocked": True,
        },
        "banking": {
            "withdrawalsSelfOnly": True,
            "nameMatchEnforced": True,
            "railDetectionReady": True,
        },
        "compliance": {
            "amlReady": True,
            "kycReady": True,
            "sanctionsScreeningReady": True,
        },
        "monitoring": {"metricsReady": True, "alertingReady": True},
    }


# --------------------------------------------------------------------------- #
#  AI/ML feedback loop
# --------------------------------------------------------------------------- #
def test_feedback_cycle_trains_only_koreid_valid_data() -> None:
    """Quarantined (non-KoreID) entries must never enter the training batch."""
    pipeline = AiMlPipelineOrchestrator()
    pipeline.mesh.ingest(
        instance_id="i1",
        kore_id="KID-1",
        aligned=True,
        entries=[{"text": "settlement corridor ZA-UK", "kind": "semantic"}],
    )
    pipeline.mesh.ingest(
        instance_id="i2",
        kore_id=None,
        aligned=False,
        entries=[{"text": "unverified payload", "kind": "semantic"}],
    )

    stats = asyncio.run(pipeline.run_feedback_cycle())

    assert stats["trained"] == 1
    assert pipeline.mesh.stats()["quarantinedEntries"] == 1
    texts = [e["text"] for e in pipeline.build_training_batch()]
    assert "unverified payload" not in texts


def test_feedback_cycle_distills_duplicates() -> None:
    """Repeated knowledge strengthens rather than bloats the corpus."""
    pipeline = AiMlPipelineOrchestrator()
    pipeline.mesh.ingest(
        instance_id="i1",
        kore_id="KID-1",
        aligned=True,
        entries=[
            {"text": "liquidity snapshot nostro", "kind": "semantic"},
            {"text": "liquidity snapshot nostro", "kind": "semantic"},
        ],
    )

    stats = asyncio.run(pipeline.run_feedback_cycle())

    assert stats["collapsed"] == 1
    assert stats["recallableAfter"] == 1
    assert stats["trained"] == 1


def test_feedback_cycle_dry_run_does_not_mutate() -> None:
    """A rehearsal measures the corpus without changing it."""
    pipeline = AiMlPipelineOrchestrator()
    pipeline.mesh.ingest(
        instance_id="i1",
        kore_id="KID-1",
        aligned=True,
        entries=[
            {"text": "duplicate fact", "kind": "semantic"},
            {"text": "duplicate fact", "kind": "semantic"},
        ],
    )
    before = pipeline.mesh.stats()["recallableEntries"]

    stats = asyncio.run(pipeline.run_feedback_cycle(dry_run=True))

    assert stats["dryRun"] is True
    assert stats["evicted"] == 0 and stats["collapsed"] == 0
    assert pipeline.mesh.stats()["recallableEntries"] == before


def test_feedback_cycle_failure_is_raised_not_swallowed() -> None:
    """NO_SILENT_FAILURES: a broken mesh must not look like a training run."""

    class _BrokenMesh:
        def snapshot(self):
            raise RuntimeError("corpus unavailable")

    events: list = []
    pipeline = AiMlPipelineOrchestrator(mesh=_BrokenMesh(), event_sink=events.append)

    with pytest.raises(RuntimeError):
        asyncio.run(pipeline.run_feedback_cycle())

    assert any(e["eventType"].endswith("failed.v1") for e in events)
    assert events[-1]["auditTopic"] == "korenet-infrastructure-errors"


# --------------------------------------------------------------------------- #
#  KCM1 launch readiness
# --------------------------------------------------------------------------- #
def test_kcm1_missing_evidence_is_no_go() -> None:
    """Unverifiable subsystems are never assumed healthy."""
    report = asyncio.run(Kcm1LaunchOrchestrator().verify_readiness())

    assert report["verdict"] == "NO-GO"
    assert report["unverified"] == len(SEQUENCE)
    assert report["financialExecution"] is False


def test_kcm1_full_evidence_is_go() -> None:
    report = asyncio.run(
        Kcm1LaunchOrchestrator(_healthy_kcm1_state()).verify_readiness()
    )

    assert report["verdict"] == "GO"
    assert report["passed"] == len(SEQUENCE)


@pytest.mark.parametrize(
    "section,mutation,runbook",
    [
        (
            "crypto",
            {"settlementDestination": "CARD"},
            "CRYPTO_ENGINE_ACTIVATION",
        ),
        (
            "cards",
            {"fundingPath": "RAW_CRYPTO"},
            "CARD_SYSTEM_ACTIVATION",
        ),
        (
            "banking",
            {"withdrawalsSelfOnly": False},
            "BANKING_RAILS_ACTIVATION",
        ),
        (
            "vaults",
            {"userFundsSegregated": False},
            "VAULT_SYSTEM_ACTIVATION",
        ),
    ],
)
def test_kcm1_rule_violations_fail_closed(
    section: str, mutation: dict, runbook: str
) -> None:
    """Each cross-cutting KCM1 rule is really enforced."""
    state = _healthy_kcm1_state()
    state[section].update(mutation)

    report = asyncio.run(Kcm1LaunchOrchestrator(state).verify_readiness())
    result = next(r for r in report["results"] if r["runbook"] == runbook)

    assert report["verdict"] == "NO-GO"
    assert result["status"] == "FAIL"
    assert result["violations"]


def test_kcm1_go_live_proposal_refused_without_go() -> None:
    orchestrator = Kcm1LaunchOrchestrator()
    report = asyncio.run(orchestrator.verify_readiness())

    proposal = orchestrator.propose_go_live_runbook(report)

    assert proposal["proposed"] is False
    assert "GO verdict is required" in proposal["reason"]


def test_kcm1_go_live_proposal_never_executes() -> None:
    orchestrator = Kcm1LaunchOrchestrator(_healthy_kcm1_state())
    report = asyncio.run(orchestrator.verify_readiness())

    proposal = orchestrator.propose_go_live_runbook(report)

    assert proposal["proposed"] is True
    assert proposal["executed"] is False
    assert proposal["requiresConfirmationPhrase"] == (
        "CONFIRM RUNBOOK EXECUTION: RB-KCM1-GO-LIVE-001"
    )


# --------------------------------------------------------------------------- #
#  Smart contracts
# --------------------------------------------------------------------------- #
def test_smart_contracts_disabled_without_node_url() -> None:
    """An unconfigured node is reported, never guessed at."""
    orchestrator = SmartContractOrchestrator(base_url="")

    assert orchestrator.enabled is False
    assert orchestrator.readiness()["status"] == "DISABLED"


def test_smart_contracts_reads_contract_list() -> None:
    orchestrator = SmartContractOrchestrator(
        base_url="http://korechain",
        transport=lambda url, timeout: {"contracts": [{"id": "c1"}, {"id": "c2"}]},
    )

    readiness = orchestrator.readiness()

    assert readiness["status"] == "OK"
    assert readiness["contractCount"] == 2


def test_smart_contracts_transport_failure_is_reported() -> None:
    """A transport error surfaces as UNREACHABLE, never as an empty success."""
    events: list = []

    def _boom(url: str, timeout: float):
        raise ConnectionError("node unreachable")

    orchestrator = SmartContractOrchestrator(
        base_url="http://korechain", transport=_boom, event_sink=events.append
    )

    assert orchestrator.readiness()["status"] == "UNREACHABLE"
    assert events and events[-1]["auditTopic"] == "korenet-infrastructure-errors"


def test_smart_contracts_state_changes_are_proposals_only() -> None:
    orchestrator = SmartContractOrchestrator(base_url="http://korechain")

    deploy = orchestrator.propose_deployment_runbook("EscrowV2")
    execute = orchestrator.propose_execution_runbook("c1", "release")

    assert deploy["executed"] is False
    assert execute["executed"] is False
    assert deploy["requiresConfirmationPhrase"].endswith(RUNBOOK_DEPLOY)
    assert execute["requiresConfirmationPhrase"].endswith(RUNBOOK_EXECUTE)


def test_smart_contracts_rejects_empty_identifiers() -> None:
    orchestrator = SmartContractOrchestrator(base_url="http://korechain")

    with pytest.raises(ValueError):
        orchestrator.get_contract_status("")
    with pytest.raises(ValueError):
        orchestrator.propose_execution_runbook("c1", "")
