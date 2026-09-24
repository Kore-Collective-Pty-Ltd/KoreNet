from pathlib import Path


ROOT = Path(__file__).parents[1]
CONTROLLER = ROOT / "CardManagementPortal.Module" / "Controllers" / "CardPortalBFFController.cs"
PAYMENTS_PAGE = ROOT / "CardManagementPortal.Module" / "wwwroot" / "payments.html"


def method_slice(source: str, method_name: str, next_method_name: str) -> str:
    start = source.index(method_name)
    end = source.index(next_method_name, start)
    return source[start:end]


def test_payment_initiation_uses_persisted_finality_api() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    method = method_slice(source, '[HttpPost("bff/initiate-payment")]', "public IActionResult GetPaymentPdfStatus")

    assert '[Authorize(Roles = "SuperAdmin,Operations,CorporateAdmin")]' in method
    assert 'CreateAuthenticatedClient("KoreNetAPI")' in method
    assert '"/api/payment/initiate"' in method
    assert "PAYMENT_INITIATION_REJECTED" in method
    assert "PAYMENT_INITIATION_UNAVAILABLE" in method
    assert "PAYMENT_INITIATION_RESPONSE_EMPTY" in method
    assert "PAYMENT_INITIATION_SCHEMA_INVALID" in method
    assert "StatusCode = (int)response.StatusCode" in method
    assert "upstream =" not in method
    assert 'userEmail = "bryan@korenet.cloud"' not in method
    assert "Guid.NewGuid" not in method
    assert 'status = "pending"' not in method
    assert "pdfJobId" not in method


def test_unconfigured_payment_reads_fail_explicitly() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    statistics = method_slice(source, "public IActionResult GetPaymentStatistics", "public IActionResult GetPaymentHistory")
    history = method_slice(source, "public IActionResult GetPaymentHistory", "public async Task<IActionResult> InitiatePaymentBff")
    pdf = method_slice(source, "public IActionResult GetPaymentPdfStatus", "public async Task<IActionResult> TrackPayment")

    assert "PAYMENT_STATISTICS_SOURCE_NOT_CONFIGURED" in statistics
    assert "valuesProvided = false" in statistics
    assert "successRate = 100" not in statistics
    assert "PAYMENT_HISTORY_SOURCE_NOT_CONFIGURED" in history
    assert "recordsProvided = false" in history
    assert "return Ok(new object[]" not in history
    assert "PAYMENT_PDF_JOB_SOURCE_NOT_CONFIGURED" in pdf
    assert "statusProvided = false" in pdf
    assert 'status = "completed"' not in pdf
    assert "progress = 100" not in pdf


def test_payment_page_has_no_false_success_defaults_or_pdf_job_claims() -> None:
    page = PAYMENTS_PAGE.read_text(encoding="utf-8-sig")
    forbidden = (
        "using default data",
        "totalPaymentsToday: 0",
        "successRate: 100",
        "PDF Ready",
        "PDF documentation generated successfully",
        "No payment history found. Initiate a payment to see it here.",
        "Payment Initiated Successfully",
        "Generate comprehensive PDF documentation",
    )
    assert not [value for value in forbidden if value in page]
    assert page.count("UNAVAILABLE") >= 8
    assert "Payment Initiation Accepted" in page
    assert "Finality Record Created" in page
    assert "Payment history source unavailable. No absence claim is made." in page
    assert "JSON.stringify(response, null, 2)" in page