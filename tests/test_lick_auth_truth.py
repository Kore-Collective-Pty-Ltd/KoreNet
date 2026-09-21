"""Contract tests: the LICK auth surface must never assert authentication it did not verify.

Before this repair every `*/authenticate` endpoint minted a session id and a
permission grant and returned `authenticated = true` without validating anything,
and `lick/authenticate` signed the caller's *own* payload (and rotated keys) then
declared success. None of them carried `[Authorize]`, so the whole surface was an
unauthenticated authentication bypass.
"""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CONTROLLER = REPO / "KoreNet.API" / "Controllers" / "LickAuthController.cs"

# The 31 uniform "*/authenticate" endpoints plus the multi-variant and sovereign ones.
GUARDED_METHODS = [
    "Authenticate",
    "MultiVariantAuth",
    "UvAuthenticate",
    "OmniViewAuthenticate",
    "OmegaCelestialAuthenticate",
    "OmegaUltraSovereignAuthenticate",
    "QuantumSovereignAuthenticate",
    "PrimeInfinityAuthenticate",
    "PrimevalGrandmasterAuthenticate",
    "GenesisAuthenticate",
    "TranscendentalAuthenticate",
    "MilitaryAuthenticate",
    "GlobalAuditAuthenticate",
    "PassportAuthenticate",
    "NoVisionAuthenticate",
    "WorldExpertAuthenticate",
    "SymbolicAuthenticate",
    "UltraAuthenticate",
    "SovereignAuthenticate",
    "QuantumAuthenticate",
    "AuditAuthenticate",
    "InfinityAuthenticate",
    "InfiniteAuthenticate",
    "CelestialAuthenticate",
    "OmegaAuthenticate",
    "PrimeAuthenticate",
    "CelestialQuantumSovereignAuthenticate",
    "WorldExpertPrimevalGrandmasterMilitaryAuthenticate",
    "OmegaPrimeInfinityCelestialTranscendentalAuthenticate",
    "ApexAuthenticate",
    "GlobalAuthenticate",
    "FullSpectrumAuthenticate",
    "LickAuthenticate",
]


@pytest.fixture(scope="module")
def source() -> str:
    return CONTROLLER.read_text(encoding="utf-8-sig")


def _body_after(source: str, method: str) -> str:
    """Return the first ~500 chars of the method body, normalised."""
    marker = f"public async Task<IActionResult> {method}("
    idx = source.index(marker)
    return " ".join(source[idx : idx + 900].split())


@pytest.mark.parametrize("method", GUARDED_METHODS)
def test_authenticate_endpoint_requires_verified_proof(source: str, method: str) -> None:
    """Every authentication endpoint must reject before it can assert success."""
    body = _body_after(source, method)
    assert "await ValidateLickProofAsync(" in body, (
        f"{method} does not validate the caller's LICK proof"
    )
    guard = "if (lickProofFailure is not null) { return lickProofFailure; }"
    assert guard in body, f"{method} does not return the proof failure"

    # The guard must come before any success assertion.
    assert body.index("ValidateLickProofAsync") < body.index("return Ok(new"), (
        f"{method} asserts success before validating"
    )


def test_helper_delegates_to_signature_validation(source: str) -> None:
    """The shared helper must perform a real cryptographic verification."""
    idx = source.index("private async Task<IActionResult?> ValidateLickProofAsync(")
    helper = " ".join(source[idx : idx + 2600].split())
    assert "_lickService.ValidateLickSignatureAsync(" in helper
    assert "if (!validation.IsValid)" in helper
    assert "return Unauthorized(" in helper
    assert '"invalid_lick_signature"' in helper


def test_helper_fails_closed_when_service_missing(source: str) -> None:
    """A missing LICK service must produce 503, never a successful authentication."""
    idx = source.index("private async Task<IActionResult?> ValidateLickProofAsync(")
    helper = " ".join(source[idx : idx + 2600].split())
    assert "if (_lickService is null)" in helper
    assert "return StatusCode(503" in helper
    assert '"lick_service_unavailable"' in helper


def test_helper_requires_all_proof_components(source: str) -> None:
    """Signer, payload and signature are all mandatory."""
    idx = source.index("private async Task<IActionResult?> ValidateLickProofAsync(")
    helper = " ".join(source[idx : idx + 2600].split())
    assert "string.IsNullOrWhiteSpace(signerId)" in helper
    assert "string.IsNullOrWhiteSpace(payload)" in helper
    assert "string.IsNullOrWhiteSpace(signature)" in helper
    assert '"lick_proof_required"' in helper


def test_sovereign_authenticate_no_longer_signs_its_own_payload(source: str) -> None:
    """`lick/authenticate` must verify the caller, not sign its own input."""
    body = _body_after(source, "LickAuthenticate")
    assert "GenerateLickSignatureAsync" not in body, (
        "LickAuthenticate still mints a signature over its own request payload"
    )
    assert "RotateLickKeysAsync" not in body, (
        "LickAuthenticate still triggers a key rotation as an unauthenticated side effect"
    )


def test_no_authenticate_endpoint_asserts_success_unconditionally(source: str) -> None:
    """No remaining endpoint may return authenticated=true without the guard."""
    for method in GUARDED_METHODS:
        body = _body_after(source, method)
        if "authenticated = true" in body:
            assert "ValidateLickProofAsync" in body, (
                f"{method} still claims authenticated=true without verification"
            )
