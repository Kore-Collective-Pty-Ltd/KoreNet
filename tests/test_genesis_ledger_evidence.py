"""Source contract: the Genesis ledger sections must not fabricate their evidence.

S13/S14/S15 previously hardcoded ``integrityValid``, ``debitCreditParity``,
``namingNormalized``, ``hierarchiesMerged``, ``balancesReconciled`` and
``crossNodeParityConfirmed`` to ``true``, and persisted ``Guid.NewGuid()`` as a ledger
checksum. V02/V03 then "verified" by reading exactly those rows, so the loop could not
fail.

Two rules are enforced here:

1. Each section takes ``IGenesisLedgerEvidence`` and fails closed when evidence is
   absent or the hash chain is broken.
2. Debit/credit sum parity is never asserted. KoreNet's shadow ledger mirrors the
   counterparty side, so an outbound payment appears only as the bank's credit;
   requiring matching debits would permanently fail a correct ledger.
"""

from __future__ import annotations

from pathlib import Path

import pytest

MODULE = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "modules"
    / "KoreNet.GenesisFinalization"
)
EXECUTORS = MODULE / "KoreNet.GenesisFinalization.Application" / "Executors"
CORE = MODULE / "KoreNet.GenesisFinalization.Core"
INFRA = MODULE / "KoreNet.GenesisFinalization.Infrastructure"

LEDGER_SECTIONS = {
    "S13_LedgerReconciliationExecutor.cs",
    "S14_GlobalLedgerMergeExecutor.cs",
    "S15_PermanentLedgerSyncExecutor.cs",
}

FABRICATED = (
    "integrityValid = true",
    "debitCreditParity = true",
    "balancesConfirmed = true",
    "namingNormalized = true",
    "hierarchiesMerged = true",
    "balancesReconciled = true",
    "crossNodeParityConfirmed = true",
)


def _read(path: Path) -> str:
    assert path.is_file(), f"missing {path}"
    return path.read_text(encoding="utf-8-sig")


@pytest.mark.parametrize("name", sorted(LEDGER_SECTIONS))
def test_section_consumes_measured_evidence(name: str) -> None:
    source = _read(EXECUTORS / name)
    assert (
        "IGenesisLedgerEvidence" in source
    ), f"{name} does not take a ledger evidence source"
    assert "_evidence.GetEvidenceAsync(ct)" in source


@pytest.mark.parametrize("name", sorted(LEDGER_SECTIONS))
def test_section_fails_closed_without_evidence(name: str) -> None:
    source = _read(EXECUTORS / name)
    assert "SectionStatus.Failed" in source, f"{name} cannot fail closed"
    assert "evidence is null" in source


@pytest.mark.parametrize("name", sorted(LEDGER_SECTIONS))
def test_section_asserts_no_fabricated_flags(name: str) -> None:
    source = _read(EXECUTORS / name)
    found = [literal for literal in FABRICATED if literal in source]
    assert found == [], f"{name} still hardcodes {found}"


def test_checksum_is_not_a_random_guid() -> None:
    source = _read(EXECUTORS / "S15_PermanentLedgerSyncExecutor.cs")
    assert (
        "Guid.NewGuid()" not in source
    ), "a random GUID is being persisted as a ledger checksum"
    assert "evidence.Checksum" in source


def test_evidence_contract_is_observed_not_assumed() -> None:
    source = _read(CORE / "Interfaces" / "IGenesisLedgerEvidence.cs")
    for member in (
        "EntryCount",
        "OrphanChainLinks",
        "DuplicateEntryHashes",
        "Checksum",
    ):
        assert member in source
    assert "ChainIntact" in source


def test_provider_computes_a_real_sha256_over_the_chain() -> None:
    source = _read(INFRA / "Evidence" / "ShadowLedgerEvidenceProvider.cs")
    assert "HashAlgorithmName.SHA256" in source
    assert "ShadowLedgerEntries" in source
    assert "PreviousEntryHash" in source
    # An unreachable source must yield null so callers fail closed.
    assert "return null;" in source


def test_empty_or_malformed_observation_cannot_establish_integrity() -> None:
    source = _read(CORE / "Interfaces" / "IGenesisLedgerEvidence.cs")
    assert "EntryCount > 0" in source
    assert "Checksum is { Length: 64 }" in source
    assert "Checksum.All(Uri.IsHexDigit)" in source
    assert "ObservedAtUtc.Kind == DateTimeKind.Utc" in source


def test_provider_is_registered() -> None:
    source = _read(INFRA / "DependencyInjection.cs")
    assert "IGenesisLedgerEvidence" in source
    assert "ShadowLedgerEvidenceProvider" in source


def test_provider_uses_one_read_only_snapshot_and_async_cancellation() -> None:
    source = _read(INFRA / "Evidence" / "ShadowLedgerEvidenceProvider.cs")
    assert "IsolationLevel.RepeatableRead" in source
    # SQL Server has no per-transaction READ ONLY mode (the PostgreSQL-only
    # "SET TRANSACTION READ ONLY" guard was retired with the SQL-only provider in
    # #7910), so read-only is enforced by issuing nothing but SELECTs.
    assert "SET TRANSACTION READ ONLY" not in source
    assert "ExecuteNonQueryAsync" not in source
    for verb in ("INSERT ", "UPDATE ", "DELETE ", "MERGE ", "TRUNCATE ", "DROP "):
        assert verb not in source.upper(), f"evidence provider must not issue {verb}"
    assert "command.Transaction = snapshot" in source
    assert "ExecuteScalarAsync(ct)" in source
    assert "ReadAsync(ct)" in source
    assert "Task.Run" not in source
    assert (
        "catch (OperationCanceledException) when (ct.IsCancellationRequested)" in source
    )
