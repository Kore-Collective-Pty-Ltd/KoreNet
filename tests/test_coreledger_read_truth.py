from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "CoreLedgerController.cs"


def _instrument_read_method() -> str:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpGet("instruments/{instrumentId}")]')
    end = source.index("/// <summary>", start + 1)
    return source[start:end]


def test_coreledger_instrument_read_requires_authentication() -> None:
    method = _instrument_read_method()

    assert "[Authorize]" in method
    assert "[AllowAnonymous]" not in method


def test_coreledger_instrument_read_delegates_to_live_resolver() -> None:
    method = _instrument_read_method()

    assert (
        'ProductionEndpointHelper.ResolveAsync(this, '
        '"coreledger/instruments/get", new { instrumentId })'
    ) in method


def test_coreledger_instrument_read_does_not_treat_audit_as_registration() -> None:
    method = _instrument_read_method()

    for false_evidence in (
        "CoreLedgerInstrumentRegistered",
        "_dbContext.AuditEvents",
        'status = "REGISTERED"',
        "registeredAt = auditRecord.Timestamp",
        "details = auditRecord.DetailsJson",
        "return Ok(",
    ):
        assert false_evidence not in method