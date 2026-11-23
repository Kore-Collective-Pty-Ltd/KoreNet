from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "CoreLedgerController.cs"


def _auth_method() -> str:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpPost("lick/authenticate")]')
    end = source.index("/// <summary>", start + 1)
    return source[start:end]


def test_coreledger_auth_validates_supplied_proof() -> None:
    method = _auth_method()

    assert "[FromBody] LickAuthRequest request" in method
    assert "_lickService.ValidateLickSignatureAsync(" in method
    assert "request.Payload" in method
    assert "request.Signature" in method
    assert "request.SignerId" in method


def test_coreledger_auth_fails_closed_for_missing_or_invalid_proof() -> None:
    method = _auth_method()

    assert "return BadRequest(" in method
    assert 'error = "lick_proof_required"' in method
    assert "if (!validation.IsValid)" in method
    assert "return Unauthorized(" in method
    assert 'error = "invalid_lick_signature"' in method
    assert "StatusCode(503" in method
    assert 'error = "lick_verifier_unavailable"' in method


def test_coreledger_auth_does_not_sign_rotate_or_leak_errors() -> None:
    method = _auth_method()

    assert "GenerateLickSignatureAsync" not in method
    assert "RotateLickKeysAsync" not in method
    assert "signature = lickResult.Signature" not in method
    assert "keyRotated" not in method
    assert "message = ex.Message" not in method