"""E15-E21 remediation tests — inbox/outbox, clock, attestation, deployment
correlation, retention, contract builder."""

import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf import lifecycle_ops, messaging  # noqa: E402
from pcf.evidence_access import BankEvidenceAccessProfile, CapabilityStatus  # noqa: E402


# ------------------------------------------------------- E15 inbox / outbox

def _inbox():
    return messaging.DurableInbox()


def test_inbox_duplicate_never_reexecutes():
    """§4 duplicate message / consumer restart — effect executes once."""
    inbox = _inbox()
    inbox.receive("m1", effect_id="FE-1", consumer="pcf", payload={"a": 1})
    calls = []
    r1 = inbox.consume("m1", consumer="pcf", handler=lambda p: calls.append(p))
    assert r1["disposition"] == "PROCESSED" and r1["effectExecuted"]
    # duplicate delivery — acknowledged, not re-executed
    r2 = inbox.receive("m1", effect_id="FE-1", consumer="pcf", payload={"a": 1})
    assert r2["disposition"] == "DUPLICATE_IGNORED"
    r3 = inbox.consume("m1", consumer="pcf", handler=lambda p: calls.append(p))
    assert r3["disposition"] == "ALREADY_PROCESSED"
    assert len(calls) == 1  # effectively-once


def test_inbox_failure_retry_then_dlq_and_replay():
    """§4 consumer failure retries, DLQs, and replays safely."""
    inbox = _inbox()
    inbox.receive("m2", effect_id="FE-2", consumer="pcf", payload={})
    inbox.MAX_ATTEMPTS = 2
    boom = lambda p: (_ for _ in ()).throw(RuntimeError("db down"))
    assert inbox.consume("m2", consumer="pcf", handler=boom)["disposition"] == "FAILED"
    assert inbox.consume("m2", consumer="pcf", handler=boom)["disposition"] == "DLQ"
    assert inbox.stats().get("DLQ") == 1
    assert inbox.replay_dlq("m2", consumer="pcf")
    ok = inbox.consume("m2", consumer="pcf", handler=lambda p: None)
    assert ok["disposition"] == "PROCESSED"


def test_durable_persistence_across_restart(tmp_path=None):
    """§3 durable persistence — state survives process restart."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "inbox.db")
        a = messaging.DurableInbox(path)
        a.receive("m9", effect_id="FE-9", consumer="pcf", payload={})
        a.consume("m9", consumer="pcf", handler=lambda p: None)
        a._db.close()
        b = messaging.DurableInbox(path)
        assert b.receive("m9", effect_id="FE-9", consumer="pcf",
                         payload={})["disposition"] == "DUPLICATE_IGNORED"
        b._db.close()


def test_outbox_retry_and_dlq():
    """§3 publisher retry/DLQ — failure doesn't lose the message."""
    out = messaging.DurableOutbox()
    oid = out.enqueue(effect_id="FE-3", message_type="EVIDENCE_REQUEST",
                      payload={"x": 1})
    assert out.stats().get("PENDING") == 1
    sent = []
    out.publish_pending(lambda t, p: sent.append(t))
    assert sent == ["EVIDENCE_REQUEST"] and out.stats().get("PUBLISHED") == 1
    # publisher restart → already-published never resends
    assert out.publish_pending(lambda t, p: sent.append(t))["published"] == 0
    out2 = messaging.DurableOutbox()
    out2.MAX_ATTEMPTS = 1
    out2.enqueue(effect_id="FE-4", message_type="X", payload={})
    bad = lambda t, p: (_ for _ in ()).throw(RuntimeError("sb down"))
    assert out2.publish_pending(bad)["dlq"] == 1


def test_dedupe_by_effect_correlation():
    """§3-4 — all messages for one FinancialEffectId are correlated."""
    inbox = _inbox()
    for mid in ("m1", "m2", "m3"):
        inbox.receive(mid, effect_id="FE-X", consumer="pcf", payload={})
    rows = messaging.dedupe_by_effect(inbox, "FE-X")
    assert len(rows) == 3 and all(r["messageId"].startswith("m") for r in rows)


# ------------------------------------------------------- E16 clock monitor

def test_clock_monitor_thresholds():
    alerts = []
    mon = lifecycle_ops.ClockIntegrityMonitor(alerter=alerts.append)
    now = datetime.now(timezone.utc)
    mon.observe(source="fnb-agent", source_time=now.isoformat())
    mon.observe(source="ksscp-sidecar",
                source_time=(now - timedelta(seconds=10)).isoformat())
    mon.observe(source="recon-svc",
                source_time=(now - timedelta(seconds=120)).isoformat())
    kinds = [a["alert"] for a in alerts]
    assert "KRPT_CLOCK_INTEGRITY_WARNING" in kinds
    assert "KRPT_CLOCK_INTEGRITY_CRITICAL" in kinds
    h = mon.health()
    assert h["sourcesMeasured"] == 3 and h["critical"] == 1


# ------------------------------------------------------- E17 attestation

def test_attestation_scheduler_runs_and_respects_interval():
    sched = lifecycle_ops.BankCapabilityAttestationScheduler(interval_seconds=3600)
    p = BankEvidenceAccessProfile(bank="FNB")
    now = datetime.now(timezone.utc)
    first = sched.run_due([p], now=now)
    assert first[0]["bank"] == "FNB" and first[0]["probe"] == "CONFIG_DERIVED"
    # not due again within interval
    assert sched.run_due([p], now=now + timedelta(minutes=30)) == []
    later = sched.run_due([p], now=now + timedelta(hours=2))
    assert len(later) == 1


# ----------------------------------------------- E18 deployment correlation

def test_deployment_correlation():
    eng = lifecycle_ops.DeploymentChangeCorrelationEngine()
    now = datetime.now(timezone.utc)
    eng.record_deployment(lifecycle_ops.DeploymentEvent(
        deployment_id="D1", environment="prod", region="za-north",
        component="ksscp-functions", version="77.7.7",
        helm_release="korenet-umbrella", started_at=now.isoformat(),
        completed_at=now.isoformat(), result="SUCCEEDED"))
    eng.record_change(kind="config", component="pcf",
                      changed_at=now.isoformat(), detail="authority.yaml")
    ans = eng.correlate(component="pcf",
                        anomaly_at=(now + timedelta(minutes=5)).isoformat())
    assert ans["answer"] == "YES" and len(ans["changes"]) == 1
    ans2 = eng.correlate(component="pcf",
                         anomaly_at=(now + timedelta(hours=3)).isoformat())
    assert ans2["answer"] == "NO_DEPLOYMENT_IN_WINDOW"


# ------------------------------------------------------- E19 retention

def test_retention_classify_and_dry_run():
    with tempfile.TemporaryDirectory() as d:
        cfg = os.path.join(d, "ret.yaml")
        with open(cfg, "w") as fh:
            fh.write(
                "categories:\n"
                "  rawBankEvidence:\n"
                "    retentionDays: 30\n"
                "    jurisdictions:\n"
                "      ZA:\n"
                "        retentionDays: 10\n"
            )
        ex = lifecycle_ops.EvidenceRetentionExecutor(config_path=cfg)
        old = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
        new = datetime.now(timezone.utc).isoformat()
        ex.place_legal_hold("ev-held", by="compliance", reason="case-1")
        out = ex.sweep([
            {"evidenceId": "ev-old", "category": "rawBankEvidence", "createdAt": old},
            {"evidenceId": "ev-held", "category": "rawBankEvidence", "createdAt": old},
            {"evidenceId": "ev-new", "category": "rawBankEvidence", "createdAt": new},
        ], dry_run=True)
        plan = {p["evidenceId"]: p for p in out["plan"]}
        assert plan["ev-old"]["action"] == "WOULD_DELETE"
        assert plan["ev-held"]["state"] == "LEGAL_HOLD"  # §10 hold wins
        assert plan["ev-new"]["state"] == "ACTIVE"
        assert out["audit"]["dryRun"] and ex.audit_log
        # unconfigured category → retain (no invented period)
        assert ex.classify(evidence_id="x", category="auditData",
                           created_at=old) == "ACTIVE"


# ----------------------------------------------- E21 contracts + gap packs

def test_onboarding_gap_dispatch_to_ops_cases():
    """§13 — gap packages route as ACCESS_REQUEST → TECHNOLOGY_OPERATIONS."""
    from pcf.opsmessaging import BankOperationsMessagingGateway
    ops = BankOperationsMessagingGateway()
    profiles = [
        BankEvidenceAccessProfile(bank="FNB", capabilities={
            "GL_ENTRY": CapabilityStatus.BANK_APPROVAL_REQUIRED}),
        BankEvidenceAccessProfile(bank="EMPTY"),
    ]
    sent = lifecycle_ops.dispatch_onboarding_gap_cases(profiles, ops)
    assert len(sent) == 2
    assert sent[0]["destination"] == "TECHNOLOGY_OPERATIONS"
    # §31 dedupe — dispatching again reuses the case
    again = lifecycle_ops.dispatch_onboarding_gap_cases(profiles[:1], ops)
    assert again[0]["caseId"] == sent[0]["caseId"]


def test_config_attestation_probe_is_honest():
    """D3 — config probe reports what config proves; live fields stay None."""
    p = BankEvidenceAccessProfile(
        bank="FNB", authentication_method="SFTP_KEY", network_path="SFTP",
        expiry="2027-01-01",
        capabilities={"STATEMENTS": CapabilityStatus.AVAILABLE_CREDENTIAL_MISSING})
    rec = lifecycle_ops.config_attestation_probe(p)
    assert rec.current_scope == "CONFIGURED"
    assert rec.current_network_path == "SFTP"
    assert rec.last_successful_auth is None  # never fabricated
    sched = lifecycle_ops.BankCapabilityAttestationScheduler()
    out = sched.run_due([p])
    assert out[0]["probe"] == "CONFIG_DERIVED"


def test_contract_only_real_data_and_gap_pack():
    p = BankEvidenceAccessProfile(
        bank="FNB",
        bank_agent="ksscp-sidecar",
        authentication_method="SFTP_KEY",
        network_path="SFTP",
        channels=({"type": "sftp"},),
        capabilities={
            "STATEMENTS": CapabilityStatus.AVAILABLE_CREDENTIAL_MISSING,
            "GL_ENTRY": CapabilityStatus.BANK_APPROVAL_REQUIRED,
        },
    )
    c = lifecycle_ops.build_integration_contract(p)
    assert c["interfaces"] == ["sftp"]
    assert c["authentication"] == "SFTP_KEY"
    assert c["sla"] == "NOT_PROVIDED"          # §12 — never guessed
    assert c["accountsResourceScope"] == "NOT_PROVIDED"
    assert "GL_ENTRY" in c["approvalDependencies"]
    gaps = lifecycle_ops.onboarding_gap_package(p)
    assert gaps["status"] == "BANK_ONBOARDING_INPUT_REQUIRED"
    owners = set(gaps["gapsByFunction"])
    assert "Bank API/Technology" in owners  # interfaces present but sla/rateLimits absent
