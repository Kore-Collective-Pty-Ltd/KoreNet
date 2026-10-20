"""Offline adapter tests; no mission, database or approval is created."""

import copy
import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def adapter(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "services" / "shared"))
    monkeypatch.syspath_prepend(str(ROOT / "services" / "omegaprime"))
    return importlib.import_module("release_assessment")


def context():
    bundle = {
        "correlationId": "fixture-correlation",
        "scope": {
            "namespace": "default",
            "service": "koreone-chip",
            "image": "korenetsacr.azurecr.io/koreone-chip@sha256:" + "a" * 64,
        },
        "evidence": {},
    }
    state = {"heartbeats": 0, "checkpoints": [], "events": []}

    def heartbeat():
        state["heartbeats"] += 1

    ctx = SimpleNamespace(
        store=type("MssqlStore", (), {})(),
        item={
            "correlationId": bundle["correlationId"],
            "payload": {"profile": "OMEGA_FULL", "bundle": bundle},
        },
        resume_state=lambda: {},
        heartbeat=heartbeat,
        checkpoint=state["checkpoints"].append,
        publish=lambda *args, **kwargs: state["events"].append((args, kwargs)),
    )
    return ctx, state


def test_worker_persists_missing_assessment_without_self_certifying(adapter):
    ctx, state = context()
    result = adapter.assess_release(ctx)
    assert result["assessment"]["status"] == "MISSING"
    assert result["evidenceComplete"] is False
    assert result["authorizesDeployment"] is False
    assert result["certificateIssued"] is False
    assert state["heartbeats"] == 1
    assert len(state["checkpoints"]) == 1
    assert state["events"][0][1]["severity"] == "HIGH"
    assert result["assessment"]["checks"]["durableCheckpoint"]["status"] == "MISSING"


def test_resume_rechecks_identical_evidence_and_retains_stable_assessment_identity(
    adapter,
):
    ctx, state = context()
    first = adapter.assess_release(ctx)
    checkpoint = copy.deepcopy(state["checkpoints"][-1])
    ctx.resume_state = lambda: checkpoint
    second = adapter.assess_release(ctx)
    assert first["assessment"]["assessmentId"] == second["assessment"]["assessmentId"]
    assert len(state["checkpoints"]) == 2


def test_changed_evidence_cannot_resume_under_old_checkpoint(adapter):
    ctx, state = context()
    adapter.assess_release(ctx)
    checkpoint = copy.deepcopy(state["checkpoints"][-1])
    ctx.resume_state = lambda: checkpoint
    ctx.item["payload"]["bundle"]["evidence"]["new-record"] = {}
    with pytest.raises(ValueError, match="different evidence"):
        adapter.assess_release(ctx)
    assert len(state["checkpoints"]) == 1


def test_memory_backend_cannot_claim_durable_continuity(adapter):
    ctx, state = context()
    ctx.store = SimpleNamespace()
    with pytest.raises(ValueError, match="durable MSSQL"):
        adapter.assess_release(ctx)
    assert not state["checkpoints"]


def test_fencing_or_heartbeat_failure_stops_before_checkpoint(adapter):
    ctx, state = context()

    def lost_lease():
        raise RuntimeError("fixture fencing rejection")

    ctx.heartbeat = lost_lease
    with pytest.raises(RuntimeError, match="fencing"):
        adapter.assess_release(ctx)
    assert not state["checkpoints"] and not state["events"]


def test_mismatched_correlation_rejected_before_persistence(adapter):
    ctx, state = context()
    ctx.item["payload"]["bundle"]["correlationId"] = "unrelated"
    with pytest.raises(ValueError, match="correlation"):
        adapter.assess_release(ctx)
    assert not state["checkpoints"]


def test_packaging_and_real_worker_registration_share_the_same_assessor():
    worker = (ROOT / "services" / "omegaprime" / "worker.py").read_text()
    dockerfile = (ROOT / "services" / "omegaprime" / "Dockerfile").read_text()
    assert '"chip-release-assessment": assess_release' in worker
    assert "from release_assessment import assess_release" in worker
    assert (
        "shared/koreone_release_assurance.py omegaprime/release_assessment.py"
        in dockerfile
    )
