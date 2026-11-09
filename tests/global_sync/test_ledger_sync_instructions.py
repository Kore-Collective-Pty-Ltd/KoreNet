"""Unit tests for :mod:`korenet_infrastructure.global_sync.ledger_sync_instructions`.

Covers:

    * fail-closed manifest validation (schema, sender block, instruction shape),
    * beneficiary resolution against config/beneficiaries records,
    * blocked-vs-registered classification,
    * EVENT LAW fields on every emitted event,
    * deterministic UETR idempotency across re-runs,
    * account-number masking (raw account data never reaches an event),
    * the semantic contract: instructions emit ``LedgerSyncInstructionRegistered``
      with ``settlementState: PENDING`` — never a bank-observation event,
      never SETTLED.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest
import yaml

from korenet_infrastructure.global_sync.ledger_sync_instructions import (
    BENEFICIARY_DIR,
    DEFAULT_MANIFEST_PATH,
    InstructionSyncError,
    _instruction_uetr,
    load_manifest,
    mask_account,
    sync_instructions,
)

MANIFEST = {
    "schema": "korenet.globalpi-ledger-sync-instructions/v1",
    "manifestId": "TEST-LSI-001",
    "source": "TEST",
    "sender": {
        "treasuryId": "TREASURY-AMERICAS-USD-001",
        "custodianBank": "JPMorgan Chase",
        "bic": "CHASUS33XXX",
        "accountRef": "UNRESOLVED",
    },
    "instructions": [
        {
            "instructionId": "TEST-OUT-001",
            "beneficiaryRef": "VANDAL-WISE-001",
            "beneficiaryName": "Guy R Vandal",
            "beneficiaryBank": "Community Federal Savings Bank (Wise USD)",
            "beneficiaryBic": "CMFGUS33XXX",
            "amount": "7777777.77",
            "currency": "USD",
            "rail": "FEDWIRE",
            "corridor": "JPM-CFSB-US",
            "purpose": "OWNER_DIRECTED_TRANSFER",
        },
        {
            "instructionId": "TEST-OUT-002",
            "beneficiaryRef": None,
            "beneficiaryName": "Nobody Onboarded",
            "beneficiaryBank": "Emirates Islamic Bank",
            "beneficiaryBic": "MEBLAEADXXX",
            "amount": "477777777.77",
            "currency": "USD",
            "rail": "SWIFT_GPI",
            "corridor": "JPM-EIB-AE",
            "purpose": "OWNER_DIRECTED_TRANSFER",
            "holdReasons": ["BENEFICIARY_ACCOUNT_MISSING — no IBAN supplied"],
        },
    ],
}


def _write_manifest(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "instructions.yaml"
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return path


def _manifest(tmp_path: Path, **overrides) -> Path:
    payload = {**MANIFEST, **overrides}
    return _write_manifest(tmp_path, payload)


def test_real_manifest_loads_and_classifies():
    manifest = load_manifest(DEFAULT_MANIFEST_PATH)
    assert manifest.manifest_id == "GLOBALPI-LSI-20261007-001"
    statuses = {i.instruction_id: i.blocked_reasons() for i in manifest.instructions}
    # Onboarded / resolvable beneficiaries register as instructions.
    assert statuses["GLOBALPI-OUT-20261007-001"] == []
    assert statuses["GLOBALPI-OUT-20261007-002"] == []
    assert statuses["GLOBALPI-OUT-20261007-003"] == []
    assert statuses["GLOBALPI-OUT-20261007-005"] == []
    # Delta Resorts resolves but carries open risk flags into the event.
    assert statuses["GLOBALPI-OUT-20261007-007"] == []
    # RBC flow resolves via Vandal's rbc-canada account (extracted from the
    # scanned PDF); Khadija resolves via the linked-account record in
    # config/accounts/beneficiaries (schema C).
    assert statuses["GLOBALPI-OUT-20261007-004"] == []
    assert statuses["GLOBALPI-OUT-20261007-006"] == []


def test_schema_validation_fails_closed(tmp_path):
    path = _manifest(tmp_path, schema="wrong")
    with pytest.raises(InstructionSyncError):
        load_manifest(path)


def test_sender_block_required(tmp_path):
    path = _manifest(tmp_path, sender={"treasuryId": "X"})
    with pytest.raises(InstructionSyncError):
        load_manifest(path)


def test_bad_amount_rejected(tmp_path):
    bad = dict(MANIFEST)
    bad["instructions"] = [dict(MANIFEST["instructions"][0], amount=1.5)]
    path = _write_manifest(tmp_path, bad)
    with pytest.raises(InstructionSyncError):
        load_manifest(path)


def test_blocked_instruction_emits_blocked_event(tmp_path):
    summary = sync_instructions(_manifest(tmp_path))
    by_id = {e["instructionId"]: e for e in summary.events}
    assert by_id["TEST-OUT-001"]["eventType"] == "LedgerSyncInstructionRegistered"
    assert by_id["TEST-OUT-002"]["eventType"] == "LedgerSyncInstructionBlocked"
    assert "BENEFICIARY_ACCOUNT_MISSING" in " ".join(
        by_id["TEST-OUT-002"]["blockedReasons"]
    )
    assert summary.registered == 1
    assert summary.blocked == 1


def test_registered_event_is_pending_never_observed(tmp_path):
    summary = sync_instructions(_manifest(tmp_path))
    event = next(
        e for e in summary.events
        if e["eventType"] == "LedgerSyncInstructionRegistered"
    )
    assert event["settlementState"] == "PENDING"
    assert event["bankObserved"] is False
    assert event["movesMoney"] is False
    # Never impersonate a bank-observation event type.
    assert "Observed" not in event["eventType"]


def test_event_law_fields_present(tmp_path):
    summary = sync_instructions(_manifest(tmp_path))
    for event in summary.events:
        for field in ("eventType", "correlationId", "causationId", "timestampUtc"):
            assert event[field], field
        uuid.UUID(event["correlationId"])


def test_uetr_deterministic_and_masked_account(tmp_path):
    summary = sync_instructions(_manifest(tmp_path))
    event = next(
        e for e in summary.events
        if e["instructionId"] == "TEST-OUT-001"
    )
    assert event["uetr"] == _instruction_uetr("TEST-OUT-001")
    uuid.UUID(event["uetr"])
    masked = event["beneficiary"]["accountMasked"]
    assert masked.startswith("****")
    assert "8312441214" not in json.dumps(summary.events)


def test_emit_publishes_and_failed_publish_surfaced(tmp_path):
    published = []
    summary = sync_instructions(
        _manifest(tmp_path), publish=lambda t, p: published.append((t, p)), emit=True
    )
    assert summary.published == 2
    assert summary.publish_failed == 0
    assert {t for t, _ in published} == {"banking-rail-events"}

    def boom(topic, payload):
        raise RuntimeError("bus down")

    summary = sync_instructions(_manifest(tmp_path), publish=boom, emit=True)
    assert summary.publish_failed == 2


def test_mask_account():
    assert mask_account("2919550605") == "****0605"
    assert mask_account("") == ""
