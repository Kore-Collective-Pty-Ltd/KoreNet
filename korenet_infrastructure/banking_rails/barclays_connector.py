"""Barclays bank API rail connector.

Uses the bank-issued ``BARCLAYS_API_KEY`` (or ``BANK_API_KEYS['barclays']``)
against the configured Barclays API endpoint.  Domestic GBP traffic maps to
Faster Payments, CHAPS or BACS; cross-border instructions use the international
payment path and remain SWIFT/pacs.008 identified end-to-end.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .api_key_bank_connector import ApiKeyBankConnector
from .base import BankingRailType, PaymentRequest

BARCLAYS_BIC = "BARCGB22"
BARCLAYS_API_BASE = "https://api.barclays.com"
BARCLAYS_DOMESTIC_PAYMENTS_PATH = "/payments/v1/domestic-payments"
BARCLAYS_INTERNATIONAL_PAYMENTS_PATH = "/payments/v1/international-payments"

_UK_RAILS = {
    BankingRailType.BACS,
    BankingRailType.CHAPS,
    BankingRailType.FPS,
}
_SWIFT_RAILS = {
    BankingRailType.SWIFT_GPI,
    BankingRailType.SWIFT_MT103,
    BankingRailType.SWIFT_PACS008,
}


class BarclaysConnector(ApiKeyBankConnector):
    """Direct Barclays API-key rail.

    Configuration:
      - ``BARCLAYS_API_KEY`` or ``BANK_API_KEYS['barclays']`` (required)
      - ``BARCLAYS_API_BASE`` / ``BARCLAYS_API_BASE_URL`` (optional)
      - ``BARCLAYS_PAYMENTS_PATH`` and
        ``BARCLAYS_INTERNATIONAL_PAYMENTS_PATH`` (optional endpoint overrides)
      - ``BARCLAYS_TOKEN_URL`` + ``BARCLAYS_CLIENT_ID`` +
        ``BARCLAYS_CLIENT_SECRET`` (optional bearer-token layer)
      - ``BARCLAYS_STATUS_PATH_TEMPLATE`` containing ``{payment_id}``
        (optional status endpoint override)
    """

    def __init__(self, rail_type: BankingRailType = BankingRailType.CHAPS) -> None:
        super().__init__(
            bank_name="Barclays Bank",
            bic=BARCLAYS_BIC,
            country="GB",
            currency="GBP",
            rail_type=rail_type,
            supported_rails=[
                BankingRailType.FPS,
                BankingRailType.CHAPS,
                BankingRailType.BACS,
                BankingRailType.SWIFT_PACS008,
                BankingRailType.SWIFT_GPI,
                BankingRailType.SWIFT_MT103,
            ],
            env_prefixes=("BARCLAYS",),
            api_key_slugs=("barclays",),
            default_api_base_url=BARCLAYS_API_BASE,
            default_payment_path=BARCLAYS_DOMESTIC_PAYMENTS_PATH,
            default_status_path_template=(
                BARCLAYS_DOMESTIC_PAYMENTS_PATH + "/{payment_id}"
            ),
        )

    def _select_rail(self, request: PaymentRequest) -> BankingRailType:
        if request.rail_type in self._supported_rails:
            return request.rail_type
        if request.currency.upper() != "GBP":
            return BankingRailType.SWIFT_PACS008
        if request.urgency == "urgent" or request.amount > 1_000_000:
            return BankingRailType.CHAPS
        if request.amount <= 1_000_000:
            return BankingRailType.FPS
        return BankingRailType.BACS

    def _payment_path_for_rail(self, rail: BankingRailType) -> str:
        if rail in _SWIFT_RAILS:
            return self._normalised_path(
                self._env("INTERNATIONAL_PAYMENTS_PATH", "SWIFT_PAYMENTS_PATH"),
                BARCLAYS_INTERNATIONAL_PAYMENTS_PATH,
            )
        return self._payment_path

    @staticmethod
    def _normalised_path(path: str, default: str) -> str:
        candidate = (path or default).strip() or default
        if not candidate.startswith("/"):
            candidate = "/" + candidate
        return candidate.rstrip("/") or "/"

    def _status_url(self, rail_payment_id: str, rail: BankingRailType) -> str:
        template = self._status_path_template
        if not template:
            template = self._payment_path_for_rail(rail) + "/{payment_id}"
        if "{payment_id}" not in template:
            template = template.rstrip("/") + "/{payment_id}"
        return self._api_base_url + self._normalised_path("", template).format(
            payment_id=rail_payment_id
        )

    def _account_scheme(self, account: str) -> str:
        compact = "".join(account.split()).upper()
        if len(compact) >= 15 and compact[:2].isalpha() and compact[2:4].isdigit():
            return "UK.OBIE.IBAN"
        return "UK.OBIE.SortCodeAccountNumber"

    def _local_instrument(self, rail: BankingRailType) -> str:
        if rail == BankingRailType.FPS:
            return "UK.OBIE.FPS"
        if rail == BankingRailType.BACS:
            return "UK.OBIE.BACS"
        if rail == BankingRailType.CHAPS:
            return "UK.OBIE.CHAPS"
        return "UK.OBIE.CHAPS"

    def _build_payment_payload(
        self, request: PaymentRequest, rail: BankingRailType
    ) -> Dict[str, Any]:
        instruction_id = request.idempotency_key or request.uetr or request.kore_id
        end_to_end = request.uetr or request.payment_reference or instruction_id
        initiation: Dict[str, Any] = {
            "InstructionIdentification": instruction_id,
            "EndToEndIdentification": end_to_end,
            "InstructedAmount": {
                "Amount": f"{float(request.amount):.2f}",
                "Currency": request.currency.upper(),
            },
            "DebtorAccount": {
                "SchemeName": self._account_scheme(request.sender_account),
                "Identification": request.sender_account,
                "Name": request.sender_name or "KoreNet Treasury",
                "SecondaryIdentification": request.sender_branch,
            },
            "CreditorAccount": {
                "SchemeName": self._account_scheme(request.beneficiary_account),
                "Identification": request.beneficiary_account,
                "Name": request.beneficiary_name,
                "SecondaryIdentification": request.beneficiary_branch,
            },
            "RemittanceInformation": {
                "Reference": request.payment_reference or end_to_end,
                "Unstructured": [
                    item
                    for item in (
                        request.remittance_info,
                        f"UETR:{request.uetr}" if request.uetr else "",
                    )
                    if item
                ],
            },
        }
        if request.beneficiary_bic:
            initiation["CreditorAgent"] = {
                "SchemeName": "UK.OBIE.BICFI",
                "Identification": request.beneficiary_bic,
            }
        if rail in _UK_RAILS:
            initiation["LocalInstrument"] = self._local_instrument(rail)
        else:
            initiation["InstructionPriority"] = "Urgent"
            initiation["ChargeBearer"] = "Shared"
            initiation["UETR"] = request.uetr

        return {
            "Data": {"Initiation": initiation},
            "Risk": {
                "PaymentContextCode": "TransferToThirdParty",
                "MerchantCategoryCode": "",
                "DeliveryAddress": None,
            },
            "Meta": {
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
        if rail in _UK_RAILS and request.currency.upper() != "GBP":
            errors.append(f"{rail.value} requires GBP currency")
        if rail in _SWIFT_RAILS and not request.beneficiary_bic:
            errors.append("SWIFT dispatch requires beneficiary BIC")
        return errors

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        result = super().validate_beneficiary(account, branch, account_type)
        result.update(
            {
                "bank": self._bank_name,
                "bic": self._bic,
                "country": "GB",
                "currency": "GBP",
                "domesticRails": [rail.value for rail in _UK_RAILS],
            }
        )
        return result
