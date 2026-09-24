from pathlib import Path


CONTROLLER = (
    Path(__file__).resolve().parents[1]
    / "KoreNet.API"
    / "Controllers"
    / "BankDocumentationController.cs"
)


def test_document_routes_require_explicit_provider_acknowledgement() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert "_bankDocumentationService.ExecuteAsync(operation, parameters, ct)" in source
    assert 'payload.TryGetProperty("success", out var success)' in source
    assert "StatusCodes.Status503ServiceUnavailable" in source
    assert 'ExecuteDocumentOperationAsync("proof-of-payment", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("deposit-slip", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("release-notes", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("mt103-confirmation", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("pay-pack", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("final-pack", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("remittance-advice", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("ott", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("compliance-certificate", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("blackscreen", request, ct)' in source
    assert 'ExecuteDocumentOperationAsync("wire-confirmation", request, ct)' in source


def test_first_document_routes_do_not_generate_local_evidence() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert '$"POP-{DateTime.UtcNow' not in source
    assert '$"DS-{DateTime.UtcNow' not in source
    assert '$"RN-{DateTime.UtcNow' not in source
    assert '$"MT103-{DateTime.UtcNow' not in source
    assert 'notarizedBy = "KORE_SOVEREIGN_DAO"' not in source
    assert 'status = "CLEARED"' not in source
    assert 'status = "VERIFIED"' not in source
    assert 'token = Guid.NewGuid()' not in source
    assert 'status = "GENERATED"' not in source
