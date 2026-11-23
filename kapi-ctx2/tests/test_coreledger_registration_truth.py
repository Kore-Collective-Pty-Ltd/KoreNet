from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "CoreLedgerController.cs"


def _registration_method() -> str:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpPost("register-instrument")]')
    end = source.index("/// <summary>", start + 1)
    return source[start:end]


def test_coreledger_registration_requires_authentication() -> None:
    method = _registration_method()

    assert "[Authorize]" in method
    assert "[AllowAnonymous]" not in method


def test_coreledger_registration_delegates_to_production_resolver() -> None:
    method = _registration_method()

    assert (
        'ProductionEndpointHelper.ResolveAsync(this, '
        '"coreledger/register-instrument", request)'
    ) in method


def test_coreledger_registration_does_not_fabricate_evidence() -> None:
    method = _registration_method()

    for fabricated_evidence in (
        "Guid.NewGuid()",
        "ComputeSHA256Hash",
        "CoreLedgerInstrumentRegistered",
        'Status = "REGISTERED"',
        "Success = true",
        "return Ok(",
    ):
        assert fabricated_evidence not in method