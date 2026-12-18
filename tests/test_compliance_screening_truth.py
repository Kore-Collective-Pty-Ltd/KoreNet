from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "ComplianceScreeningController.cs"
RESOLVER = ROOT / "KoreNet.API" / "Services" / "ProductionEndpointResolver.cs"

SCREENING_ROUTES = (
    '[HttpPost("ofac/exact-match")]',
    '[HttpPost("ofac/fuzzy-match")]',
    '[HttpPost("ofac/alias-match")]',
    '[HttpPost("check")]',
)


def _controller() -> str:
    return CONTROLLER.read_text(encoding="utf-8-sig")


def test_screening_routes_require_authentication() -> None:
    source = _controller()

    for route in SCREENING_ROUTES:
        start = source.index(route)
        end = source.index("public ", start)
        assert "[Authorize]" in source[start:end]


def test_class_level_allow_anonymous_does_not_override_authorize() -> None:
    source = _controller()
    start = source.index('[Route("api/v1/compliance")]')
    end = source.index("public class ComplianceScreeningController", start)

    assert "[AllowAnonymous]" not in source[start:end]


def test_screening_routes_delegate_to_resolver() -> None:
    source = _controller()

    for operation in (
        "compliance/ofac/exact-match",
        "compliance/ofac/fuzzy-match",
        "compliance/ofac/alias-match",
        "compliance/check",
    ):
        assert f'ProductionEndpointHelper.ResolveAsync(this, "{operation}", request)' in source


def test_screening_does_not_fabricate_clearance() -> None:
    source = _controller()

    for fabricated in (
        'status = "COMPLIANT"',
        "isOverallCompliant = true",
        "complianceScore = 1.0",
        'ofacStatus = "CLEAR"',
        'fatfStatus = "COMPLIANT"',
        'baselStatus = "WELL_CAPITALIZED"',
        "isMatch = false",
        "return Ok(Array.Empty<object>());",
    ):
        assert fabricated not in source


def test_resolver_fails_closed_on_sanctions_operations() -> None:
    resolver = RESOLVER.read_text(encoding="utf-8-sig")
    start = resolver.index('case "compliance/ofac/exact-match":')
    end = resolver.index("case ", resolver.index("no-live-sanctions-screening"))
    block = resolver[start:end]

    assert 'case "compliance/ofac/fuzzy-match":' in block
    assert 'case "compliance/ofac/alias-match":' in block
    assert 'FailClosed(operation, serviceName, "no-live-sanctions-screening")' in block
