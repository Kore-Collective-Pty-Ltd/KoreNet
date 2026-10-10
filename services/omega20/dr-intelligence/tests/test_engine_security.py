"""Unit tests for readiness scoring, gap detection, runbooks, engine and security.

These tests assert exact Decimal readiness scores, deterministic status
classification, gap severities (with tier-1 escalation), propose-only runbook
shaping, report aggregates, and the fail-closed security behaviour of the LICK
signer, JWT verifier and upstream client. All computations use the deterministic
NOW reference clock injected by the shared fixtures.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List

import pytest
from dr.config import Settings
from dr.engine import DrEngine
from dr.gaps import detect_gaps
from dr.models import DrInventory, GapType, ProtectedResource, ReadinessStatus, Severity
from dr.readiness import compute_readiness
from dr.runbooks import build_proposals
from dr.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from dr.upstream import UpstreamClient, UpstreamError


def _by_name(settings: Settings, now: datetime, resources: List[ProtectedResource]):
    return {
        rec.resource_name: rec for rec in compute_readiness(resources, settings, now)
    }


def _gaps(settings: Settings, now: datetime, resources: List[ProtectedResource]):
    return detect_gaps(compute_readiness(resources, settings, now), settings)


def _gaps_for(gaps, resource_name: str):
    return [g for g in gaps if g.resource_name == resource_name]


# --------------------------------------------------------------------------- #
# Readiness scoring
# --------------------------------------------------------------------------- #
def test_readiness_scores_exact(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    r = _by_name(settings, now, all_resources)
    assert r["prod-db"].readiness_score == Decimal("1.0000")
    assert r["search-index"].readiness_score == Decimal("0.5150")
    assert r["batch-archive"].readiness_score == Decimal("0.0150")
    assert r["cache-store"].readiness_score == Decimal("0.8750")


def test_dimension_scores_exact(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    b = _by_name(settings, now, all_resources)["search-index"].dimensions
    assert b.backup_freshness == Decimal("0.5000")
    assert b.rpo_compliance == Decimal("0.5000")
    assert b.rto_readiness == Decimal("0.2000")
    assert b.drill_recency == Decimal("0.5000")
    assert b.retention_compliance == Decimal("1.0000")


def test_readiness_scores_are_decimal(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    for item in compute_readiness(all_resources, settings, now):
        assert isinstance(item.readiness_score, Decimal)


def test_status_classification(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    r = _by_name(settings, now, all_resources)
    assert r["prod-db"].status == ReadinessStatus.HEALTHY
    assert r["search-index"].status == ReadinessStatus.DEGRADED
    assert r["batch-archive"].status == ReadinessStatus.FAILING
    assert r["cache-store"].status == ReadinessStatus.DEGRADED


def test_readiness_sorted_worst_first(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    ordered = [
        rec.resource_name for rec in compute_readiness(all_resources, settings, now)
    ]
    assert ordered == ["batch-archive", "search-index", "cache-store", "prod-db"]


def test_healthy_resource_is_perfect(
    settings: Settings, now: datetime, resource_prod_db: ProtectedResource
) -> None:
    [rec] = compute_readiness([resource_prod_db], settings, now)
    assert rec.status == ReadinessStatus.HEALTHY
    d = rec.dimensions
    assert d.backup_freshness == Decimal("1.0000")
    assert d.rpo_compliance == Decimal("1.0000")
    assert d.rto_readiness == Decimal("1.0000")
    assert d.drill_recency == Decimal("1.0000")
    assert d.retention_compliance == Decimal("1.0000")


# --------------------------------------------------------------------------- #
# Gap detection
# --------------------------------------------------------------------------- #
def test_healthy_resource_has_no_gaps(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    assert _gaps_for(_gaps(settings, now, all_resources), "prod-db") == []


def test_degraded_standard_gaps(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    gaps = _gaps_for(_gaps(settings, now, all_resources), "search-index")
    kinds = {(g.gap_type, g.severity) for g in gaps}
    assert (GapType.STALE_BACKUP, Severity.MEDIUM) in kinds
    assert (GapType.RPO_BREACH, Severity.HIGH) in kinds
    assert (GapType.STALE_DRILL, Severity.LOW) in kinds
    assert (GapType.NO_REPLICA, Severity.LOW) in kinds
    assert (GapType.RTO_GAP, Severity.MEDIUM) in kinds
    assert len(gaps) == 5


def test_tier1_failing_gaps_escalate(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    gaps = _gaps_for(_gaps(settings, now, all_resources), "batch-archive")
    kinds = {(g.gap_type, g.severity) for g in gaps}
    assert (GapType.STALE_BACKUP, Severity.CRITICAL) in kinds
    assert (GapType.RPO_BREACH, Severity.CRITICAL) in kinds
    assert (GapType.NO_REPLICA, Severity.CRITICAL) in kinds
    assert (GapType.NO_DRILL, Severity.HIGH) in kinds
    assert (GapType.RTO_GAP, Severity.HIGH) in kinds
    assert (GapType.RETENTION_SHORT, Severity.HIGH) in kinds
    assert len(gaps) == 6


def test_backup_only_gap_for_cache_store(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    gaps = _gaps_for(_gaps(settings, now, all_resources), "cache-store")
    assert len(gaps) == 1
    assert gaps[0].gap_type == GapType.STALE_BACKUP
    assert gaps[0].severity == Severity.MEDIUM


def test_no_drill_versus_stale_drill(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    gaps = _gaps(settings, now, all_resources)
    batch = {g.gap_type for g in _gaps_for(gaps, "batch-archive")}
    search = {g.gap_type for g in _gaps_for(gaps, "search-index")}
    assert GapType.NO_DRILL in batch and GapType.STALE_DRILL not in batch
    assert GapType.STALE_DRILL in search and GapType.NO_DRILL not in search


def test_gaps_sorted_critical_first(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    gaps = _gaps(settings, now, all_resources)
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
    }
    numeric = [order[g.severity] for g in gaps]
    assert numeric == sorted(numeric)


def test_total_gap_count(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    assert len(_gaps(settings, now, all_resources)) == 12


# --------------------------------------------------------------------------- #
# Runbook proposals (propose-only)
# --------------------------------------------------------------------------- #
def test_proposals_shape_and_phrases(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    gaps = _gaps(settings, now, all_resources)
    proposals = build_proposals(gaps, settings, "corr-123")

    by_target = {}
    for p in proposals:
        by_target.setdefault(p.target, set()).add(p.runbook_id)

    assert by_target["search-index"] == {
        "RB-DR-TRIGGER-BACKUP-001",
        "RB-DR-TIGHTEN-SCHEDULE-001",
        "RB-DR-SCHEDULE-DRILL-001",
        "RB-DR-ADD-REPLICA-001",
    }
    assert by_target["batch-archive"] == {
        "RB-DR-TRIGGER-BACKUP-001",
        "RB-DR-TIGHTEN-SCHEDULE-001",
        "RB-DR-SCHEDULE-DRILL-001",
        "RB-DR-ADD-REPLICA-001",
        "RB-DR-EXTEND-RETENTION-001",
    }
    assert by_target["cache-store"] == {"RB-DR-TRIGGER-BACKUP-001"}
    assert "prod-db" not in by_target

    for p in proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"
        assert p.correlation_id == "corr-123"


def test_proposals_are_deduplicated(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    gaps = _gaps(settings, now, all_resources)
    proposals = build_proposals(gaps, settings, "corr-123")
    keys = [(p.target, p.runbook_id) for p in proposals]
    assert len(keys) == len(set(keys))


def test_replica_and_rto_share_one_runbook(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    # NO_REPLICA and RTO_GAP both map to RB-DR-ADD-REPLICA-001 and must collapse
    # to a single proposal for a given resource.
    gaps = _gaps(settings, now, all_resources)
    proposals = build_proposals(gaps, settings, "corr-123")
    add_replica = [
        p
        for p in proposals
        if p.target == "batch-archive" and p.runbook_id == "RB-DR-ADD-REPLICA-001"
    ]
    assert len(add_replica) == 1


def test_total_proposal_count(
    settings: Settings, now: datetime, all_resources: List[ProtectedResource]
) -> None:
    gaps = _gaps(settings, now, all_resources)
    assert len(build_proposals(gaps, settings, "corr-123")) == 10


# --------------------------------------------------------------------------- #
# Engine + report aggregation
# --------------------------------------------------------------------------- #
def test_engine_report_aggregates(
    settings: Settings,
    signer: LickSigner,
    now: datetime,
    all_resources: List[ProtectedResource],
) -> None:
    engine = DrEngine(settings, signer)
    report = engine.analyze(DrInventory(resources=all_resources), "corr-abc", now)

    assert report.resource_count == 4
    assert report.all_resources_ready is False
    assert report.failing_count == 1
    assert report.correlation_id == "corr-abc"
    assert len(report.gaps) == 12
    assert len(report.proposals) == 10
    assert report.lick_signature is not None


def test_engine_all_ready_when_healthy(
    settings: Settings,
    signer: LickSigner,
    now: datetime,
    resource_prod_db: ProtectedResource,
) -> None:
    engine = DrEngine(settings, signer)
    report = engine.analyze(DrInventory(resources=[resource_prod_db]), "c1", now)
    assert report.all_resources_ready is True
    assert report.failing_count == 0
    assert report.gaps == []
    assert report.proposals == []


def test_engine_signature_covers_report(
    settings: Settings,
    signer: LickSigner,
    now: datetime,
    all_resources: List[ProtectedResource],
) -> None:
    engine = DrEngine(settings, signer)
    report = engine.analyze(DrInventory(resources=all_resources), "corr-sig", now)
    sig = report.lick_signature
    assert sig is not None
    assert sig["algorithm"] == "HMAC-SHA256"
    assert sig["keyId"] == "dr-lick-dev"

    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    restored = LickSignature(
        signature=sig["signature"],
        timestamp=sig["timestamp"],
        nonce=sig["nonce"],
        key_id=sig["keyId"],
    )
    assert signer.verify(signable, restored) is True


# --------------------------------------------------------------------------- #
# Security: LICK signer
# --------------------------------------------------------------------------- #
def test_lick_signature_verifies(signer: LickSigner) -> None:
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig) is True
    assert sig.to_dict()["algorithm"] == "HMAC-SHA256"


def test_lick_signature_rejects_tampered_payload(signer: LickSigner) -> None:
    sig = signer.sign({"a": 1})
    assert signer.verify({"a": 2}, sig) is False


def test_lick_dev_key_id(signer: LickSigner) -> None:
    assert signer.enabled is True
    assert signer.key_id == "dr-lick-dev"


def test_lick_disabled_raises() -> None:
    signer = LickSigner(Settings(lick_allow_dev_key=False))
    assert signer.enabled is False
    with pytest.raises(SecurityError) as excinfo:
        signer.sign({"a": 1})
    assert excinfo.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert excinfo.value.http_status == 503


# --------------------------------------------------------------------------- #
# Security: JWT verifier
# --------------------------------------------------------------------------- #
def test_jwt_not_enforced_returns_anonymous() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=False))
    claims = verifier.verify(None)
    assert claims.get("_verified") is False
    assert claims.get("sub") == "anonymous"


def test_jwt_enforced_missing_token_raises() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=True))
    assert verifier.enforced is True
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify(None)
    assert excinfo.value.code == "JWT_MISSING"
    assert excinfo.value.http_status == 401


def test_jwt_enforced_without_key_raises() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify("some.token.value")
    assert excinfo.value.code == "JWT_KEY_NOT_PROVISIONED"
    assert excinfo.value.http_status == 503


# --------------------------------------------------------------------------- #
# Security: HS256 fleet service-token path
# --------------------------------------------------------------------------- #
def _service_token(secret: str, **claims) -> str:
    import time

    import jwt as pyjwt

    now = int(time.time())
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "sub": "mcp-dr-intelligence",
        "iat": now,
        "exp": now + 300,
    }
    payload.update(claims)
    return pyjwt.encode(payload, secret, algorithm="HS256")


def _svc_settings(secret: str = "svc-secret") -> Settings:
    return Settings(
        auth_enforce=True,
        jwt_public_key="unused-rs256-placeholder",
        korenet_jwt_secret=secret,
    )


def test_jwt_hs256_service_token_accepted() -> None:
    verifier = JwtVerifier(_svc_settings())
    claims = verifier.verify(_service_token("svc-secret"))
    assert claims.get("_verified") is True
    assert claims.get("_auth_method") == "hs256-fleet-service"
    assert claims.get("sub") == "mcp-dr-intelligence"


def test_jwt_hs256_wrong_secret_rejected() -> None:
    verifier = JwtVerifier(_svc_settings())
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify(_service_token("other-secret"))
    assert excinfo.value.code == "JWT_INVALID"
    assert excinfo.value.http_status == 401


def test_jwt_hs256_wrong_issuer_rejected() -> None:
    verifier = JwtVerifier(_svc_settings())
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify(_service_token("svc-secret", iss="evil.example"))
    assert excinfo.value.code == "JWT_CLAIMS_REJECTED"
    assert excinfo.value.http_status == 401


def test_jwt_hs256_wrong_audience_rejected() -> None:
    verifier = JwtVerifier(_svc_settings())
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify(_service_token("svc-secret", aud="evil.example"))
    assert excinfo.value.code == "JWT_CLAIMS_REJECTED"
    assert excinfo.value.http_status == 401


def test_jwt_hs256_expired_rejected() -> None:
    import time

    verifier = JwtVerifier(_svc_settings())
    now = int(time.time())
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify(
            _service_token("svc-secret", iat=now - 600, exp=now - 300)
        )
    assert excinfo.value.code == "JWT_INVALID"
    assert excinfo.value.http_status == 401


def test_jwt_hs256_fleet_issuer_accepted() -> None:
    verifier = JwtVerifier(_svc_settings())
    claims = verifier.verify(
        _service_token(
            "svc-secret",
            iss="https://auth.korenet.cloud",
            aud="korenet-fleet",
        )
    )
    assert claims.get("_verified") is True


def test_jwt_hs256_rejected_when_secret_unconfigured() -> None:
    verifier = JwtVerifier(
        Settings(
            auth_enforce=True,
            jwt_public_key="unused-rs256-placeholder",
            korenet_jwt_secret="",
        )
    )
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify(_service_token("svc-secret"))
    assert excinfo.value.code == "JWT_INVALID"
    assert excinfo.value.http_status == 401


# --------------------------------------------------------------------------- #
# Security: upstream client fail-closed
# --------------------------------------------------------------------------- #
def test_upstream_not_configured_raises() -> None:
    client = UpstreamClient(Settings())
    assert client.configured is False
    with pytest.raises(UpstreamError) as excinfo:
        client.snapshot("corr-1")
    assert excinfo.value.code == "UPSTREAM_NOT_CONFIGURED"
    assert excinfo.value.http_status == 503


def test_parse_inventory_accepts_list_and_dict() -> None:
    from_list = UpstreamClient.parse_inventory(
        [
            {
                "resourceName": "svc-a",
                "lastBackupAt": "2026-01-15T10:00:00+00:00",
                "backupFrequencyHours": 6,
                "rpoTargetMinutes": 60,
                "rtoTargetMinutes": 60,
            }
        ]
    )
    assert len(from_list.resources) == 1
    assert from_list.resources[0].resource_name == "svc-a"

    from_dict = UpstreamClient.parse_inventory(
        {
            "source": "test",
            "resources": [
                {
                    "resourceName": "svc-b",
                    "lastBackupAt": "2026-01-15T10:00:00+00:00",
                    "backupFrequencyHours": 6,
                    "rpoTargetMinutes": 60,
                    "rtoTargetMinutes": 60,
                }
            ],
        }
    )
    assert from_dict.source == "test"
    assert from_dict.resources[0].resource_name == "svc-b"


def test_parse_inventory_rejects_bad_shape() -> None:
    with pytest.raises(UpstreamError) as excinfo:
        UpstreamClient.parse_inventory("not-a-payload")
    assert excinfo.value.code == "UPSTREAM_HTTP_ERROR"
