from korenet_infrastructure.banking_rails.base import BankingRailType
from korenet_infrastructure.banking_rails.base import PaymentRequest as RailPaymentRequest
from korenet_infrastructure.banking_rails.base import PaymentStatus as RailPaymentStatus
from korenet_infrastructure.banking_rails.capitec_connector import (
    CAPITEC_BRANCH,
    CapitecConnector,
)
from korenet_infrastructure.banking_rails.rail_dispatcher import SA_BANK_REGISTRY, RailDispatcher


def _make_initialized_dispatcher() -> RailDispatcher:
    dispatcher = RailDispatcher()
    results = dispatcher.initialize(SA_BANK_REGISTRY)
    assert results
    return dispatcher


def test_capitec_connector_normalizes_legacy_branch_alias() -> None:
    connector = CapitecConnector()

    result = connector.validate_beneficiary(
        "1051305969", "450105", "Current Account"
    )

    assert result["valid"]
    assert result["normalized_branch"] == CAPITEC_BRANCH
    assert any("normalized" in warning for warning in result["warnings"])


def test_dispatch_payment_normalizes_legacy_capitec_branch() -> None:
    from types import SimpleNamespace

    dispatcher = _make_initialized_dispatcher()
    # Fail-closed init leaves SBZAZAJJ disconnected without bank credentials;
    # the behaviour under test is beneficiary normalization upstream of the
    # sender rail, so a connected stand-in sender is sufficient.
    def _initiate(payment_request, **_kwargs):
        from korenet_infrastructure.banking_rails.base import PaymentResponse

        return PaymentResponse(
            kore_id=payment_request.kore_id,
            uetr=payment_request.uetr,
            status=RailPaymentStatus.DISPATCHED,
            rail_payment_id="rail-cap-legacy-1",
            rail_type=payment_request.rail_type,
        )

    sender_bic = dispatcher._resolve_connector_bic("SBZAZAJJ")
    dispatcher._connectors[sender_bic] = SimpleNamespace(
        connected=True, initiate_payment=_initiate
    )
    request = RailPaymentRequest(
        kore_id="KID-TXN-cap-legacy-branch",
        uetr="test-uetr-cap-legacy-branch",
        sender_name="Standard Bank Treasury",
        sender_account="001234567",
        sender_bic="SBZAZAJJ",
        beneficiary_name="Capiteus Pty Ltd",
        beneficiary_account="1051305969",
        beneficiary_bic="CABLZAJJ",
        beneficiary_branch="450105",
        amount=10.00,
        currency="ZAR",
        rail_type=BankingRailType.SAMOS_RTGS,
        urgency="urgent",
    )

    response = dispatcher.dispatch_payment(
        request, rail_override=BankingRailType.SAMOS_RTGS
    )

    assert response.status == RailPaymentStatus.DISPATCHED
    assert request.beneficiary_branch == "450105"