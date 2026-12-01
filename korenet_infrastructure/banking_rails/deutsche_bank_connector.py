"""Deutsche Bank API rail connector.

Uses the bank-issued ``DEUTSCHEBANK_API_KEY`` (or
``BANK_API_KEYS['deutschebank']``) against the configured Deutsche Bank API
endpoint.  EUR instructions map to SEPA SCT, SEPA Instant or TARGET2;
non-EUR/cross-border instructions use the cross-border payment path and remain
SWIFT/pacs.008 identified end-to-end.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .api_key_bank_connector import ApiKeyBankConnector, _first_present
from .base import BankingRailType, PaymentRequest

DEUTSCHE_BANK_BIC = "DEUTDEFF"
DEUTSCHE_BANK_API_BASE = "https://api.db.com"
DEUTSCHE_PAYMENT_INITIATION_BASE = "/gw/dbapi/paymentInitiation/payments/v1"

_EU_RAILS = {
    BankingRailType.SEPA_SCT,
    BankingRailType.SEPA_INST,
    BankingRailType.TARGET2,
}
_SWIFT_RAILS = {
    BankingRailType.SWIFT_GPI,
    BankingRailType.SWIFT_MT103,
    BankingRailType.SWIFT_PACS008,
}


class DeutscheBankConnector(ApiKeyBankConnector):
    """Direct Deutsche Bank API-key rail.

    Configuration:
      - ``DEUTSCHEBANK_API_KEY`` or ``BANK_API_KEYS['deutschebank']`` (required)
      - ``DEUTSCHEBANK_API_BASE`` / ``DEUTSCHEBANK_API_BASE_URL`` (optional)
      - ``DEUTSCHEBANK_PAYMENTS_PATH``,
        ``DEUTSCHEBANK_INSTANT_PAYMENTS_PATH``,
        ``DEUTSCHEBANK_TARGET2_PAYMENTS_PATH`` and
        ``DEUTSCHEBANK_SWIFT_PAYMENTS_PATH`` (optional endpoint overrides)
      - ``DEUTSCHEBANK_TOKEN_URL`` + ``DEUTSCHEBANK_CLIENT_ID`` +
        ``DEUTSCHEBANK_CLIENT_SECRET`` (optional bearer-token layer)
      - ``DEUTSCHEBANK_STATUS_PATH_TEMPLATE`` containing ``{payment_id}``
        (optional status endpoint override)
    """

    def __init__(self, rail_type: BankingRailType = BankingRailType.SEPA_SCT) -> None:
        super().__init__(
            bank_name="Deutsche Bank",
            bic=DEUTSCHE_BANK_BIC,
            country="DE",
            currency="EUR",
            rail_type=rail_type,
            supported_rails=[
                BankingRailType.SEPA_SCT,
                BankingRailType.SEPA_INST,
                BankingRailType.TARGET2,
                BankingRailType.SWIFT_PACS008,
                BankingRailType.SWIFT_GPI,
                BankingRailType.SWIFT_MT103,
            ],
            env_prefixes=("DEUTSCHEBANK", "DEUTSCHE_BANK", "BANK_DEUTSCHE"),
            api_key_slugs=("deutschebank", "deutsche-bank", "deutsche_bank"),
            default_api_base_url=DEUTSCHE_BANK_API_BASE,
            default_payment_path=(
                DEUTSCHE_PAYMENT_INITIATION_BASE + "/sepa-credit-transfers"
            ),
            default_status_path_template=(
                DEUTSCHE_PAYMENT_INITIATION_BASE + "/sepa-credit-transfers/{payment_id}"
            ),
        )

    def _select_rail(self, request: PaymentRequest) -> BankingRailType:
        if request.rail_type in self._supported_rails:
            return request.rail_type
        if request.currency.upper() != "EUR":
            return BankingRailType.SWIFT_PACS008
        if request.urgency == "urgent":
            return (
                BankingRailType.SEPA_INST
                if request.amount <= 100_000
                else BankingRailType.TARGET2
            )
        return BankingRailType.SEPA_SCT

    @staticmethod
    def _normalised_path(path: str, default: str) -> str:
        candidate = (path or default).strip() or default
        if not candidate.startswith("/"):
            candidate = "/" + candidate
        return candidate.rstrip("/") or "/"

    def _payment_path_for_rail(self, rail: BankingRailType) -> str:
        if rail in _SWIFT_RAILS:
            return self._normalised_path(
                self._env("SWIFT_PAYMENTS_PATH", "INTERNATIONAL_PAYMENTS_PATH"),
                DEUTSCHE_PAYMENT_INITIATION_BASE + "/cross-border-credit-transfers",
            )
        if rail == BankingRailType.SEPA_INST:
            return self._normalised_path(
                self._env("INSTANT_PAYMENTS_PATH", "SEPA_INST_PAYMENTS_PATH"),
                DEUTSCHE_PAYMENT_INITIATION_BASE + "/instant-sepa-credit-transfers",
            )
        if rail == BankingRailType.TARGET2:
            return self._normalised_path(
                self._env("TARGET2_PAYMENTS_PATH", "TARGET2_PATH"),
                DEUTSCHE_PAYMENT_INITIATION_BASE + "/target2-credit-transfers",
            )
        return self._payment_path

    def _status_url(self, rail_payment_id: str, rail: BankingRailType) -> str:
        template = self._status_path_template
        if not template:
            template = self._payment_path_for_rail(rail) + "/{payment_id}"
        if "{payment_id}" not in template:
            template = template.rstrip("/") + "/{payment_id}"
        return self._api_base_url + self._normalised_path("", template).format(
            payment_id=rail_payment_id
        )

    def _payment_product(self, rail: BankingRailType) -> str:
        if rail == BankingRailType.SEPA_INST:
            return "instant-sepa-credit-transfers"
        if rail == BankingRailType.TARGET2:
            return "target2-credit-transfers"
        if rail in _SWIFT_RAILS:
            return "cross-border-credit-transfers"
        return "sepa-credit-transfers"

    def _build_payment_payload(
        self, request: PaymentRequest, rail: BankingRailType
    ) -> Dict[str, Any]:
        instruction_id = request.idempotency_key or request.uetr or request.kore_id
        end_to_end = request.uetr or request.payment_reference or instruction_id
        remittance = _first_present(
            request.remittance_info,
            request.payment_reference,
            f"UETR:{request.uetr}" if request.uetr else "",
        )
        return {
            "paymentProduct": self._payment_product(rail),
            "debtorAccount": {
                "iban": request.sender_account,
                "currency": request.currency.upper(),
                "name": request.sender_name or "KoreNet Treasury",
            },
            "debtorAgent": request.sender_bic or self._bic,
            "creditorAgent": request.beneficiary_bic,
            "creditorName": request.beneficiary_name,
            "creditorAccount": {
                "iban": request.beneficiary_account,
                "currency": request.currency.upper(),
            },
            "creditorAddress": {
                "country": "DE" if request.currency.upper() == "EUR" else ""
            },
            "instructedAmount": {
                "currency": request.currency.upper(),
                "amount": f"{float(request.amount):.2f}",
            },
            "chargeBearer": "SLEV" if rail in _EU_RAILS else "SHAR",
            "endToEndIdentification": end_to_end,
            "instructionIdentification": instruction_id,
            "uetr": request.uetr,
            "remittanceInformationUnstructured": remittance,
            "requestedExecutionDate": request.metadata.get(
                "requested_execution_date", ""
            ),
            "metadata": {
                "koreId": request.kore_id,
                "rail": rail.value,
                "correlationId": request.uetr,
                "causationId": request.kore_id,
            },
        }

    def _validate_payment_request(
        self, request: PaymentRequest, rail: BankingRailType
    ) -> List[str]:
        errors = super()._validate_payment_request(request, rail)
        if rail in _EU_RAILS and request.currency.upper() != "EUR":
            errors.append(f"{rail.value} requires EUR currency")
        if rail in _SWIFT_RAILS and not request.beneficiary_bic:
            errors.append("SWIFT dispatch requires beneficiary BIC")
        if rail == BankingRailType.SEPA_INST and request.amount > 100_000:
            errors.append("SEPA Instant amount exceeds the EUR 100,000 rail limit")
        return errors

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        result = super().validate_beneficiary(account, branch, account_type)
        result.update(
            {
                "bank": self._bank_name,
                "bic": self._bic,
                "country": "DE",
                "currency": "EUR",
                "domesticRails": [rail.value for rail in _EU_RAILS],
            }
        )
        return result
