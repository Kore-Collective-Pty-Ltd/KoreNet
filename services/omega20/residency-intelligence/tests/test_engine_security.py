"""Engine, scoring, runbook, and security tests for residency-intelligence."""

from __future__ import annotations

from decimal import Decimal
from typing import List

import pytest

from res.checks import assess_asset, assess_assets
from res.config import Settings
from res.engine import ResidencyEngine
from res.models import AssetStatus, DataAsset, ResidencySnapshot
from res.runbooks import (
    RB_ATTACH_POLICY,
    RB_BLOCK_CROSSBORDER,
    RB_MIGRATE,
    RB_PIN_REGION,
    build_proposals,
)
from res.security import (
    JwtVerifier,
    LickSignature,
    LickSigner,
    SecurityError,
    new_correlation_id,
)
from res.upstream import UpstreamClient, UpstreamError


# --------------------------------------------------------------------------
# Deterministic scoring
# --------------------------------------------------------------------------
def test_asset_statuses_and_scores(assets: List[DataAsset], settings: Settings) -> None:
    by_name = {a.name: assess_asset(a, settings) for a in assets}

    compliant = by_name["customer-pii"]
    assert compliant.status is AssetStatus.COMPLIANT
    assert compliant.sovereignty_score == Decimal("1.0000")
    assert compliant.region_of_record_violation is False
    assert compliant.policy_gap is False

    violation = by_name["orders-ledger"]
    assert violation.status is AssetStatus.VIOLATION
    assert violation.sovereignty_score == Decimal("0.1250")
    assert violation.region_of_record_violation is True
    assert violation.out_of_boundary_regions == ["US"]
    assert violation.cross_border_regions == ["EU"]
    assert violation.policy_gap is True

    warn = by_name["events-telemetry"]
    assert warn.status is AssetStatus.WARN
    assert warn.sovereignty_score == Decimal("0.8750")
    assert warn.region_unpinned is True
    assert warn.region_of_record_violation is False
    assert warn.policy_gap is False


def test_assess_assets_sorted_worst_first(
    assets: List[DataAsset], settings: Settings
) -> None:
    results = assess_assets(assets, settings)
    statuses = [r.status for r in results]
    assert statuses == [
        AssetStatus.VIOLATION,
        AssetStatus.WARN,
        AssetStatus.COMPLIANT,
    ]


# --------------------------------------------------------------------------
# Runbook proposals (propose-only)
# --------------------------------------------------------------------------
def test_runbook_proposals_cover_all_gaps(
    assets: List[DataAsset], settings: Settings
) -> None:
    cid = new_correlation_id()
    scored = assess_assets(assets, settings)
    proposals = build_proposals(scored, cid)
    ids = {p.runbook_id for p in proposals}

    assert RB_MIGRATE in ids
    assert RB_BLOCK_CROSSBORDER in ids
    assert RB_ATTACH_POLICY in ids
    assert RB_PIN_REGION in ids

    for p in proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"
        assert p.correlation_id == cid


# --------------------------------------------------------------------------
# Engine + LICK signing
# --------------------------------------------------------------------------
def test_engine_signs_report(
    assets: List[DataAsset], settings: Settings, signer: LickSigner
) -> None:
    cid = new_correlation_id()
    engine = ResidencyEngine(settings, signer)
    report = engine.analyze(ResidencySnapshot(assets=assets), cid)

    assert report.correlation_id == cid
    assert report.asset_count == 3
    assert report.all_assets_compliant is False
    assert report.violation_count == 1
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"
    assert report.proposals, "expected remediation proposals"


def test_lick_sign_and_verify_roundtrip(signer: LickSigner) -> None:
    assert signer.enabled is True
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig) is True
    tampered = LickSignature(
        signature=sig.signature,
        timestamp=sig.timestamp,
        nonce=sig.nonce,
        key_id=sig.key_id,
    )
    assert signer.verify({"a": 2, "b": "two"}, tampered) is False


def test_lick_signer_disabled_refuses_to_sign() -> None:
    disabled = LickSigner(Settings(lick_key=None, lick_allow_dev_key=False))
    assert disabled.enabled is False
    with pytest.raises(SecurityError) as exc:
        disabled.sign({"x": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert exc.value.http_status == 503


# --------------------------------------------------------------------------
# Inbound JWT (fail-closed)
# --------------------------------------------------------------------------
def test_jwt_enforced_missing_token_401() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.code == "JWT_MISSING"
    assert exc.value.http_status == 401


def test_jwt_not_enforced_allows_anonymous() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=False))
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["verified"] is False


# --------------------------------------------------------------------------
# Upstream fail-closed
# --------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_upstream_not_configured_fails_closed() -> None:
    client = UpstreamClient(Settings(metrics_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        await client.snapshot(new_correlation_id())
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"
    assert exc.value.http_status == 503


def test_upstream_parse_snapshot_maps_aliases() -> None:
    snapshot = UpstreamClient.parse_snapshot(
        {
            "assets": [
                {
                    "name": "ledger",
                    "classification": "PCI",
                    "regionOfRecord": "ZA",
                    "allowedRegions": ["ZA"],
                    "actualRegions": ["ZA"],
                }
            ]
        }
    )
    assert isinstance(snapshot, ResidencySnapshot)
    assert snapshot.assets[0].name == "ledger"
    assert snapshot.assets[0].region_of_record == "ZA"
