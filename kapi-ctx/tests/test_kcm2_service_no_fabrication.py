from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "CardManagementPortal.Module" / "Services"
PROGRAM = ROOT / "CardManagementPortal.Module" / "Program.cs"


def test_card_service_requires_source_backed_financial_and_card_data() -> None:
    source = (SERVICES / "CardManagementPortalService.cs").read_text(
        encoding="utf-8-sig"
    )

    assert "GetRequiredAsync<DashboardData>" in source
    assert "GetRequiredAsync<CardDetails>" in source
    assert "GetRequiredAsync<TransactionHistory>" in source
    assert "GetRequiredAsync<SpendingAnalytics>" in source
    assert "GetRequiredAsync<RewardsInfo>" in source
    assert "PostRequiredAsync<RedemptionRequest, RedemptionResult>" in source
    assert "KoreCard returned an empty response" in source
    assert "/settings" in source
    assert "/api/notifications/preferences" in source
    assert ".Where(dispute => dispute.CardId == normalizedCardId)" in source

    forbidden = (
        "return Task.FromResult(new DashboardData",
        "return Task.FromResult(new CardDetails",
        "return Task.FromResult(new SpendingAnalytics",
        "return Task.FromResult(new RewardsInfo",
        'CardholderName: "Cardholder"',
        'Message: "Redemption successful"',
    )
    assert not [value for value in forbidden if value in source]


def test_omniversal_service_verifies_real_capabilities_and_fails_closed() -> None:
    source = (SERVICES / "CardsKMAOmniversalIntegrationService.cs").read_text(
        encoding="utf-8-sig"
    )
    program = PROGRAM.read_text(encoding="utf-8-sig")

    assert "Task.Delay(1" not in source
    assert 'QuantumSignature = $"QS-CARDS-KMA-' not in source
    assert "VerifyCapabilitiesAsync" in source
    assert "response.EnsureSuccessStatusCode()" in source
    assert "ReadCapabilities" in source
    assert "BuildPhaseResult" in source
    assert (
        'return await VerifyCapabilitiesAsync("LickVariantsValidation", "LICKAPI", '
        '"/api/capabilities/variants", AllLickVariants, ct);' in source
    )
    assert "_httpClientFactory.CreateClient(clientName).GetAsync(path, ct)" in source
    assert (
        "var missing = expected.Where(item => !actual.Contains(item)).ToArray();"
        in source
    )
    assert (
        "BuildPhaseResult(phaseName, expected.Count, expected.Count - missing.Length, missing)"
        in source
    )
    assert (
        "BuildPhaseResult(phaseName, expected.Count, 0, expected, ex.Message)" in source
    )
    assert (
        'throw new InvalidDataException("Capability response does not contain an array.")'
        in source
    )
    assert (
        "result.LickSignature = _lickSigner.Sign(signaturePayload, timestamp);"
        in source
    )
    assert "result.LickSignaturePayload = signaturePayload;" in source
    assert "result.LickSignatureTimestamp = timestamp;" in source
    assert "Success = successful == total" in source
    assert "FailedItems" in source
    assert 'AddHttpClient("KMAAPI"' in program
    assert 'AddHttpClient("LICKAPI"' in program
    assert 'AddHttpClient("UVAPI"' in program
