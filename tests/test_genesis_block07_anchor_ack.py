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
    start = source.index(f" {method}(")
    remainder = source[start:]
    end = re.search(r"\n    public ", remainder)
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
    assert guard_at < success_at, (
        f"{method} records {success_event} before verifying the anchor"
    )


@pytest.mark.parametrize("method", sorted(STATE_CHANGING_OPERATIONS))
def test_guard_precedes_broadcast(method: str) -> None:
    body = _method_body(_source(), method)
    if "BroadcastAsync" not in body:
        pytest.skip(f"{method} does not broadcast")
    assert body.index(GUARD) < body.index("BroadcastAsync"), (
        f"{method} broadcasts an unacknowledged anchor"
    )


def test_unacknowledged_anchor_is_reported_as_failure() -> None:
    source = _source()
    assert 'AnchorNotAcknowledged = "' in source
    # Each guard returns a typed failure result carrying the reason.
    assert source.count(GUARD) == len(STATE_CHANGING_OPERATIONS)
    assert source.count("AnchorNotAcknowledged);") == len(STATE_CHANGING_OPERATIONS)
