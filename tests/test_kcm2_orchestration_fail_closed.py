from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "CardManagementPortal.Module/Controllers/OrchestrationBFFController.cs"


def test_orchestration_routes_require_authentication_and_never_invent_success() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")

    class_header = source[source.index("[ApiController]") : source.index("public class OrchestrationBFFController")]
    assert "[Authorize]" in class_header
    assert "[AllowAnonymous]" not in class_header
    assert "return Ok(new { success = true" not in source
    assert 'error = "UPSTREAM_RESPONSE_EMPTY"' in source
    assert 'error = "UPSTREAM_RESPONSE_INVALID_JSON"' in source
    assert "JsonDocument.Parse(content)" in source
    assert "return base.Content(content, contentType)" in source


def test_passport_request_does_not_grant_unsourced_privileges() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index("public async Task<IActionResult> IssueSovereignPassport")
    end = source.index("public async Task<IActionResult> ValidateCitizenship", start)
    passport = source[start:end]

    assert 'passportType = "SOVEREIGN_GLOBAL_MILITARY"' not in passport
    assert "globalAccess = true" not in passport
    assert "militaryGrade = true" not in passport
    assert "universalRights = true" not in passport
    assert 'expertStatus = "World Expert Omniversal Military Global Sovereign"' not in passport
    assert "biometricRequired = request.BiometricRequired" in passport
    assert 'EmptyUpstreamResponse("passport-issuance"' in passport
