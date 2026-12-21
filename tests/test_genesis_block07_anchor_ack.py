"""Source contract: Genesis Block 07 must not report success without a KoreChain anchor.

``IKoreChainClient.AnchorTamperLockAsync`` returns ``AnchorResult`` whose ``AnchorHash``
and ``TxId`` are filled with ``""`` when the chain response omits them, so a 2xx from
KoreChain is not by itself an acknowledgement. Every state-changing Genesis Block 07
operation must therefore verify the acknowledgement before it seals, broadcasts, or
returns ``Success = true``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

SERVICE = (
    Path(__file__).resolve().parents[1]
    / "GenesisBlock07.Module"
    / "Services"
    / "GenesisBlock07Service.cs"
)

GUARD = "if (!IsAnchorAcknowledged(anchorResult))"

# method name -> audit event emitted only on the success path
STATE_CHANGING_OPERATIONS = {
    "CreateGenesisBlockAsync": "GenesisBlock07Created",
    "SealGenesisEpochAsync": "GenesisEpochSealed",
    "RegisterSignatoryAsync": "SignatoryRegistered",
    "AuthorizeOperationAsync": "OperationAuthorized",
    "AnchorToLedgerAsync": "LedgerAnchored",
    "InitializeMoneySupplyLayerAsync": "MoneySupplyLayerInitialized",
}


def _source() -> str:
    assert SERVICE.is_file(), f"missing {SERVICE}"
    return SERVICE.read_text(encoding="utf-8-sig")


def _method_body(source: str, method: str) -> str:
    declaration = re.search(
        rf"^    (?:public|private|internal|protected) [^\n]*\b{re.escape(method)}\(",
        source,
        re.MULTILINE,
    )
    assert declaration is not None, f"missing declaration for {method}"
    start = declaration.start()
    remainder = source[start:]
    end = re.search(r"\n    (?:public|private|internal|protected) ", remainder)
    return remainder[: end.start()] if end else remainder


def test_acknowledgement_predicate_requires_hash_and_txid() -> None:
    body = _method_body(_source(), "IsAnchorAcknowledged")
    assert "anchorResult.AnchorHash" in body
    assert "anchorResult.TxId" in body
    assert "IsNullOrWhiteSpace" in body


@pytest.mark.parametrize("method", sorted(STATE_CHANGING_OPERATIONS))
def test_operation_guards_the_anchor(method: str) -> None:
    body = _method_body(_source(), method)
    assert "AnchorTamperLockAsync" in body, f"{method} does not anchor"
    assert GUARD in body, f"{method} does not verify the KoreChain acknowledgement"


@pytest.mark.parametrize(
    ("method", "success_event"), sorted(STATE_CHANGING_OPERATIONS.items())
)
def test_guard_precedes_success_reporting(method: str, success_event: str) -> None:
    body = _method_body(_source(), method)
    guard_at = body.index(GUARD)
    success_at = body.index(f'_auditTrail.LogAsync("{success_event}"')
    assert (
        guard_at < success_at
    ), f"{method} records {success_event} before verifying the anchor"


@pytest.mark.parametrize("method", sorted(STATE_CHANGING_OPERATIONS))
def test_guard_precedes_broadcast(method: str) -> None:
    body = _method_body(_source(), method)
    if "BroadcastAsync" not in body:
        pytest.skip(f"{method} does not broadcast")
    assert body.index(GUARD) < body.index(
        "BroadcastAsync"
    ), f"{method} broadcasts an unacknowledged anchor"


def test_unacknowledged_anchor_is_reported_as_failure() -> None:
    source = _source()
    assert 'AnchorNotAcknowledged = "' in source
    # Each guard returns a typed failure result carrying the reason.
    assert source.count(GUARD) == len(STATE_CHANGING_OPERATIONS)
    assert source.count("AnchorNotAcknowledged);") == len(STATE_CHANGING_OPERATIONS)


@pytest.mark.parametrize("method", ["ComputeGenesisBlockHash", "ComputeFinalityProof"])
def test_commitment_helpers_have_no_runtime_entropy(method: str) -> None:
    body = _method_body(_source(), method)
    assert not re.search(r"UtcNow|DateTime\.Now|Ticks|Guid\.NewGuid|Random", body)


def test_ledger_anchor_hash_uses_only_recorded_inputs() -> None:
    body = _method_body(_source(), "AnchorToLedgerAsync")
    assert 'ComputeHash($"{request.EpochId}:{request.Layer}:{request.DataHash}")' in body


@pytest.mark.parametrize(
    "method,event",
    [
        ("GetGenesisStateAsync", "GenesisStateQueryRefused"),
        ("GetSignatoriesAsync", "SignatoriesQueryRefused"),
        ("GetLedgerAnchorAsync", "LedgerAnchorQueryRefused"),
        ("GetMoneySupplyLayersAsync", "MoneySupplyLayersQueryRefused"),
    ],
)
def test_unpersisted_queries_refuse_without_chain_mutation(method: str, event: str) -> None:
    body = _method_body(_source(), method)
    assert "throw new InvalidOperationException(NoPersistedGenesisState)" in body
    assert f'_auditTrail.LogAsync("{event}"' in body
    assert "_logger.LogError" in body
    assert "AnchorTamperLockAsync" not in body
    assert "BroadcastAsync" not in body
    assert "return " not in body


def test_health_reports_liveness_without_claiming_production_readiness() -> None:
    body = _method_body(_source(), "GetHealthAsync")
    assert 'new GenesisHealthResult(true, "7.7.7", "GenesisBlock07", false,' in body
    grpc_source = SERVICE.with_name("GenesisBlock07GrpcService.cs").read_text(encoding="utf-8-sig")
    grpc_body = _method_body(grpc_source, "GetHealthStatus")
    assert "ProductionReady = false" in grpc_body


def test_http_readiness_is_unavailable_but_liveness_remains_ok() -> None:
    program = SERVICE.parents[1].joinpath("Program.cs").read_text(encoding="utf-8-sig")
    readiness = program.split('app.MapGet("/health/ready",', 1)[1].split('app.MapGet(', 1)[0]
    assert "Status503ServiceUnavailable" in readiness
    assert "GENESIS_EVIDENCE_UNRESOLVED" in readiness
    assert 'app.MapGet("/health/live", () => Results.Ok(' in program
    # Readiness is anchor-evidence-bound (f65745cb): productionReady may only
    # be claimed inside the anchor-verified branch - the 503 tail must not.
    assert "productionReady = verified" in program
