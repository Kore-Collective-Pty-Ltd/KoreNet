from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "ISDOController.cs"
RESOLVER = ROOT / "KoreNet.API" / "Services" / "ProductionEndpointResolver.cs"


def _controller() -> str:
    return CONTROLLER.read_text(encoding="utf-8-sig")


def test_isdo_registry_and_compliance_delegate_to_resolver() -> None:
    source = _controller()

    for operation in ("isdo/register", "isdo/get", "compliance/check"):
        assert f'ProductionEndpointHelper.ResolveAsync(this, "{operation}"' in source


def test_isdo_does_not_fabricate_registration_or_clearance() -> None:
    source = _controller()

    for fabricated in (
        'isdoId = $"ISDO-{Guid.NewGuid()',
        'checkId = $"ISDO-CHK-{Guid.NewGuid()',
        "compliant = true",
        'status = "REGISTERED"',
    ):
        assert fabricated not in source


def test_isdo_get_does_not_report_active_for_unknown_ids() -> None:
    source = _controller()
    start = source.index('[HttpGet("{isdoId}")]')
    end = source.index("/// <summary>", start + 1)
    method = source[start:end]

    assert 'status = "ACTIVE"' not in method
    assert "return Ok(" not in method


def test_resolver_fails_closed_on_isdo_registry() -> None:
    resolver = RESOLVER.read_text(encoding="utf-8-sig")
    start = resolver.index('case "isdo/register":')
    end = resolver.index("case ", resolver.index("no-live-isdo-registry"))
    block = resolver[start:end]

    assert 'case "isdo/get":' in block
    assert 'FailClosed(operation, serviceName, "no-live-isdo-registry")' in block
