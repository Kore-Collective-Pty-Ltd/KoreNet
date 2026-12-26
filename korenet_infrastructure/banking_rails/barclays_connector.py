"""Barclays bank API rail connector.

Uses the bank-issued ``BARCLAYS_API_KEY`` (or ``BANK_API_KEYS['barclays']``)
against the configured Barclays API endpoint.  Domestic GBP traffic maps to
Faster Payments, CHAPS or BACS; cross-border instructions use the international
payment path and remain SWIFT/pacs.008 identified end-to-end.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Tuple

from .api_key_bank_connector import ApiKeyBankConnector
from .base import BankingRailType, PaymentRequest

BARCLAYS_BIC = "BARCGB22"
BARCLAYS_API_BASE = "https://api.barclays.com"
BARCLAYS_DOMESTIC_PAYMENTS_PATH = "/payments/v1/domestic-payments"
BARCLAYS_INTERNATIONAL_PAYMENTS_PATH = "/payments/v1/international-payments"
BARCLAYS_QUANTUM_PAYMENTS_PATH = "/payments/quantum"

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
      - ``BARCLAYS_API_KEY``, ``BARCLAYS_QUANTUM_API_KEY`` or
        ``BANK_API_KEYS['barclays']`` (required)
      - ``BARCLAYS_API_BASE`` / ``BARCLAYS_API_BASE_URL`` (optional)
      - ``BARCLAYS_API_MODE=quantum`` for the Quantum API Bearer/payments
        contract; otherwise the Open Banking ``x-api-key`` contract is used
      - ``BARCLAYS_PAYMENTS_PATH``, ``BARCLAYS_QUANTUM_PAYMENTS_PATH`` and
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
        self._api_mode = ""

    def _resolve_api_key(self, credentials: Dict[str, Any]) -> str:
        return os.environ.get(
            "BARCLAYS_QUANTUM_API_KEY", ""
        ).strip() or super()._resolve_api_key(credentials)

    def _resolve_configuration(self, credentials: Dict[str, Any]) -> None:
        super()._resolve_configuration(credentials)
        self._api_mode = (
            str(credentials.get("api_mode") or self._env("API_MODE") or "")
            .strip()
            .lower()
        )
        if self._api_mode != "quantum":
            return
        self._payment_path = self._normalised_path(
            self._env("QUANTUM_PAYMENTS_PATH", "PAYMENTS_PATH", "PAYMENT_PATH"),
            BARCLAYS_QUANTUM_PAYMENTS_PATH,
        )
        if not self._env("STATUS_PATH_TEMPLATE", "STATUS_PATH"):
            self._status_path_template = self._payment_path + "/{payment_id}"

    def _auth_headers(self) -> Dict[str, str]:
        if self._api_mode == "quantum" and self._api_key:
            return {
                "Authorization": f"Bearer {self._api_key}",
                "X-Quantum-Protocol": "FIDO3-Biometric",
            }
        return super()._auth_headers()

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
        if self._api_mode == "quantum":
            return self._payment_path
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

    @staticmethod
    def _quantum_signatures(request: PaymentRequest) -> List[Dict[str, Any]]:
        raw = request.metadata.get("quantum_signatures") or request.metadata.get(
            "quantumSignatures"
        )
        if not isinstance(raw, list):
            return []
        signatures: List[Dict[str, Any]] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            signatures.append(
                {
                    "signer": str(
                        item.get("signer") or item.get("Signer") or ""
                    ).strip(),
                    "signature": str(
                        item.get("signature") or item.get("Signature") or ""
                    ).strip(),
                    "quantum_proof": str(
                        item.get("quantum_proof")
                        or item.get("quantumProof")
                        or item.get("QuantumProof")
                        or ""
                    ).strip(),
                    "biometric_hash": str(
                        item.get("biometric_hash")
                        or item.get("biometricHash")
                        or item.get("BiometricHash")
                        or ""
                    ).strip(),
                    "timestamp": item.get("timestamp") or item.get("Timestamp"),
                }
            )
        return signatures

    def _build_payment_payload(
        self, request: PaymentRequest, rail: BankingRailType
    ) -> Dict[str, Any]:
        if self._api_mode == "quantum":
            return {
                "vault_id": request.metadata.get("vault_id")
                or request.metadata.get("vaultId")
                or request.sender_account,
                "destination_account": request.beneficiary_account,
                "amount": float(request.amount),
                "currency": request.currency.upper(),
                "payment_type": request.metadata.get("payment_type")
                or request.metadata.get("paymentType")
                or rail.value,
                "quantum_signatures": self._quantum_signatures(request),
                "compliance_checks": {
                    "aml_screening": True,
                    "sanctions_check": True,
                    "fraud_detection": True,
                },
                "metadata": {
                    "koreId": request.kore_id,
                    "uetr": request.uetr,
                    "idempotencyKey": request.idempotency_key,
                    "paymentReference": request.payment_reference,
                },
            }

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

    def _response_identifiers(self, body: Dict[str, Any]) -> Tuple[str, str, str]:
        if self._api_mode != "quantum":
            return super()._response_identifiers(body)
        payment_id = (
            body.get("paymentId")
            or body.get("transactionId")
            or body.get("paymentReference")
            or body.get("transactionHash")
            or ""
        )
        reference = (
            body.get("paymentReference")
            or body.get("transactionHash")
            or body.get("reference")
            or ""
        )
        confirmation = (
            body.get("transactionHash")
            or body.get("confirmationNumber")
            or body.get("confirmation_number")
            or ""
        )
        return str(payment_id), str(reference), str(confirmation)

    def _validate_payment_request(
        self, request: PaymentRequest, rail: BankingRailType
    ) -> List[str]:
        errors = super()._validate_payment_request(request, rail)
        if self._api_mode == "quantum":
            signatures = self._quantum_signatures(request)
            if len(signatures) < 2:
                errors.append(
                    "Quantum dispatch requires at least two quantum_signatures in payment metadata"
                )
            required = ("signer", "signature", "quantum_proof", "biometric_hash")
            if any(
                not all(signature.get(field) for field in required)
                for signature in signatures
            ):
                errors.append(
                    "Each quantum signature requires signer, signature, quantum_proof and biometric_hash"
                )
            return errors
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
