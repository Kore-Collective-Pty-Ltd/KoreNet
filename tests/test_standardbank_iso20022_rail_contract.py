from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SERVICE = (
    REPO / "KoreNet.API" / "Services" / "StandardBankIso20022OrchestrationService.cs"
)
INTERFACE = REPO / "KoreNet.API" / "Services" / "IStandardBankApiService.cs"


def test_standardbank_orchestrator_passes_h2h_rail_before_cancellation_token() -> None:
    service = SERVICE.read_text(encoding="utf-8")
    interface = INTERFACE.read_text(encoding="utf-8")

    assert "StandardBankRail rail = StandardBankRail.H2H" in interface
    assert "SubmitH2HPain001Async(request, StandardBankRail.H2H," in service
    assert "PollH2HStatusesAsync(uetr, null, StandardBankRail.H2H, ct)" in service
    assert (
        "paymentId,\n                StandardBankRail.H2H,\n                ct"
        in service
    )
    assert "SubmitH2HPain001Async(request, ct)" not in service
    assert "PollH2HStatusesAsync(uetr, null, ct)" not in service
