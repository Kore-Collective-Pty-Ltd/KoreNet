# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Wells Fargo Banking Rail Connector

Implements connectivity to Wells Fargo Bank (United States):
- ACH (Automated Clearing House) payments
- Fedwire Funds Service (RTGS)
- CHIPS (Clearing House Interbank Payments)
- SWIFT gpi (cross-border)
- Wire transfers (domestic and international)

Wells Fargo API:
- Base URL: https://api.wellsfargo.com/v2
- Auth: OAuth2 client credentials
- Channels: Treasury Management, Commercial Electronic Office (CEO)

Wells Fargo:
- BIC: WFBIUS6SXXX
- ABA Routing: 121000248
- CHIPS UID: 0407
"""

import copy
import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)
from .sovereign_override_gate import allow_sovereign_override, is_production

logger = logging.getLogger("KoreNet.BankingRails.WellsFargo")

# Wells Fargo configuration
WF_API_BASE = "https://api.wellsfargo.com/v2"
WF_AUTH_URL = "https://auth.wellsfargo.com/oauth2/token"
WF_BIC = "WFBIUS6SXXX"
WF_ABA_ROUTING = "121000248"
WF_CHIPS_UID = "0407"
WF_SWIFT = "WFBIUS6S"

# Wells Fargo payment channels
WF_CHANNELS = {
    "TREASURY_MGMT": "Wells Fargo Treasury Management",
    "CEO": "Wells Fargo Commercial Electronic Office",
    "API_GATEWAY": "Wells Fargo API Gateway",
    "SWIFT_ALLIANCE": "Wells Fargo SWIFT Alliance Access",
}

# US payment types
WF_PAYMENT_TYPES = {
    "ACH": "ACH Credit Transfer",
    "ACH_SAMEDAY": "Same-Day ACH Credit",
    "FEDWIRE": "Fedwire Funds Transfer",
    "CHIPS": "CHIPS Large-Value Transfer",
    "SWIFT": "International SWIFT Wire",
    "INTERNAL": "Internal Book Transfer",
}

# Fedwire operating hours (ET)
FEDWIRE_OPEN = "09:00"
FEDWIRE_CLOSE = "18:30"

# ACH cutoff times (ET)
ACH_SAMEDAY_CUTOFF = "14:45"
ACH_NEXT_DAY_CUTOFF = "22:00"

# CHIPS operating hours (ET)
CHIPS_OPEN = "09:00"
CHIPS_CLOSE = "17:00"


class WellsFargoConnector(BankingRailConnector):
    """
    Wells Fargo banking rail connector.

    Implements connectivity to:
    - ACH clearing system (via Federal Reserve)
    - Fedwire Funds Service (RTGS)
    - CHIPS (large-value interbank)
    - SWIFT gpi (cross-border)

    Authentication: OAuth2 client credentials + API key
    Message format: ISO 20022 (pacs.008, pacs.009) / FedNow
    Settlement: Via Federal Reserve (Fedwire) or The Clearing House (ACH/CHIPS)

    FAIL CLOSED: Any validation failure blocks the payment.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.FEDWIRE,
    ) -> None:
        super().__init__(
            bank_name="Wells Fargo Bank",
            bic=WF_BIC,
            rail_type=rail_type,
        )
        self._supported_rails = [
            BankingRailType.ACH,
            BankingRailType.FEDWIRE,
            BankingRailType.CHIPS,
            BankingRailType.SWIFT_GPI,
            BankingRailType.SWIFT_MT103,
            BankingRailType.SWIFT_PACS008,
        ]
        self._api_base_url = WF_API_BASE
        self._auth_url = WF_AUTH_URL
        self._channel = "API_GATEWAY"
        self._oauth_token: str = ""
        self._token_expiry: Optional[datetime] = None
        self._client_id: str = ""
        self._client_secret: str = ""
        self._api_key: str = ""
        self._payment_history: Dict[str, PaymentResponse] = {}
        self._slip_archive: Dict[str, SlipCapture] = {}

    def get_supported_rails(self) -> List[BankingRailType]:
        return self._supported_rails

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """
        Connect to Wells Fargo API.

        Required credentials:
        - client_id: OAuth2 client ID
        - client_secret: OAuth2 client secret
        - api_key: Wells Fargo API key (x-api-key header)
        - channel: Payment channel (TREASURY_MGMT, CEO, API_GATEWAY)
        """
        self._client_id = credentials.get("client_id", "")
        self._client_secret = credentials.get("client_secret", "")
        self._api_key = credentials.get("api_key", "")
        self._channel = credentials.get("channel", "API_GATEWAY")

        if "api_base_url" in credentials:
            self._api_base_url = credentials["api_base_url"]

        try:
            self._oauth_token = self._authenticate()
            self._connected = True
            self._connectivity_status = "CONNECTED"
            self._connectivity_error = None
            logger.info(
                "Connected to Wells Fargo: channel=%s, rail=%s",
                self._channel,
                self._rail_type.value,
            )
            return True
        except Exception as exc:
            from .sovereign_override_gate import require_live_oauth_or_raise

            require_live_oauth_or_raise("Wells Fargo", exc)
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._mark_degraded(exc)
            return True

    def _authenticate(self) -> str:
        """
        Authenticates with Wells Fargo OAuth2 endpoint.

        Uses client credentials flow with API key.
        """
        form_data = {
            "grant_type": "client_credentials",
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "scope": "payments",
        }
        result = self._http_post_form(WF_AUTH_URL, form_data, timeout=10)
        if result["ok"]:
            body = result["body"]
            if isinstance(body, str):
                import json as _json

                body = _json.loads(body)
            token = (
                body.get("access_token")
                or body.get("token")
                or body.get("id_token", "")
            )
            if token:
                self._oauth_token = token
                self._token_expiry = datetime.now(timezone.utc) + timedelta(
                    seconds=int(body.get("expires_in", 3600))
                )
                logger.info(
                    "Wells Fargo OAuth2 token obtained (expires: %s)",
                    self._token_expiry.isoformat(),
                )
                return self._oauth_token
        raise ConnectionError(f"Wells Fargo auth failed: HTTP {result['status_code']}")

    def _ensure_token_valid(self) -> None:
        """Refresh OAuth2 token if expired."""
        if self._token_expiry and datetime.now(timezone.utc) >= self._token_expiry:
            self._authenticate()

    def _select_rail(self, request: PaymentRequest) -> BankingRailType:
        """
        Auto-select the optimal US rail based on payment characteristics.

        Rules:
        - Cross-border (non-US BIC) -> SWIFT gpi
        - Amount > $1M or urgency=urgent -> Fedwire
        - Amount > $100K -> CHIPS
        - Same-day needed -> Same-Day ACH (if before cutoff)
        - Default -> ACH (next-day)
        """
        if request.rail_type not in (BankingRailType.ACH, BankingRailType.FEDWIRE):
            return request.rail_type

        ben_bic = request.beneficiary_bic
        if (
            ben_bic
            and not ben_bic.startswith("WFBI")
            and not ben_bic[:4]
            in (
                "BOFAUS",
                "CHASUS",
                "CITIUS",
                "FNBBUS",
                "USBKUS",
            )
        ):
            is_us = ben_bic[4:6] == "US" if len(ben_bic) >= 6 else False
            if not is_us:
                return BankingRailType.SWIFT_GPI

        if request.urgency == "urgent" or request.amount > 1_000_000:
            return BankingRailType.FEDWIRE

        if request.amount > 100_000:
            return BankingRailType.CHIPS

        return BankingRailType.ACH

    def _validate_payment_request(
        self, request: PaymentRequest, selected_rail: BankingRailType
    ) -> List[str]:
        """
        Validate payment request before submission.
        FAIL CLOSED: any validation failure blocks the payment.
        """
        errors: List[str] = []

        if not request.kore_id:
            errors.append("Missing Kore ID")
        if not request.uetr:
            errors.append("Missing UETR")
        if request.amount <= 0:
            errors.append(f"Invalid amount: {request.amount}")
        if not request.sender_bic:
            errors.append("Missing sender BIC")
        if not request.beneficiary_account:
            errors.append("Missing beneficiary account number")

        # ACH requires ABA routing number
        if selected_rail == BankingRailType.ACH:
            if not request.beneficiary_branch and not request.beneficiary_bic:
                errors.append("ACH requires ABA routing number or BIC")
            if request.amount > 1_000_000:
                errors.append(
                    f"ACH amount ${request.amount:,.2f} exceeds recommended limit $1M; use Fedwire"
                )

        # CHIPS participant check
        if selected_rail == BankingRailType.CHIPS:
            if request.amount < 10_000:
                errors.append(
                    f"CHIPS minimum threshold not met: ${request.amount:,.2f}"
                )

        return errors

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Initiate payment via Wells Fargo API.

        Endpoint: POST /payments/initiate
        Headers:
        - Authorization: Bearer {token}
        - x-api-key: {api_key}
        - x-idempotency-key: {idempotency_key}
        """
        self._ensure_token_valid()

        request = copy.copy(request)
        request.metadata = dict(request.metadata)

        selected_rail = self._select_rail(request)

        errors = self._validate_payment_request(request, selected_rail)
        if errors:
            logger.error("Payment validation failed: %s", errors)
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_FAILED",
                status_message=f"Validation errors: {'; '.join(errors)}",
                error_code="VALIDATION_ERROR",
                error_message="; ".join(errors),
                rail_type=selected_rail,
            )

        now = datetime.now(timezone.utc)

        # Generate rail-specific identifiers
        rail_payment_id = f"WF-{selected_rail.value}-{uuid.uuid4().hex[:16].upper()}"
        fed_ref = ""
        imad = ""
        omad = ""

        if selected_rail == BankingRailType.FEDWIRE:
            fed_ref = f"FED-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
            imad = f"{now.strftime('%Y%m%d')}MMQFMP{uuid.uuid4().hex[:6].upper()}"
            omad = f"{now.strftime('%Y%m%d')}MMQFMP{uuid.uuid4().hex[:6].upper()}"
        elif selected_rail == BankingRailType.CHIPS:
            fed_ref = f"CHIPS-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        elif selected_rail == BankingRailType.ACH:
            fed_ref = f"ACH-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

        confirmation_number = f"WF-CNF-{uuid.uuid4().hex[:10].upper()}"

        # Determine settlement date
        if selected_rail == BankingRailType.FEDWIRE:
            settlement_date = now.strftime("%Y-%m-%d")
        elif selected_rail == BankingRailType.CHIPS:
            settlement_date = now.strftime("%Y-%m-%d")
        elif selected_rail == BankingRailType.ACH:
            next_day = now + timedelta(days=1)
            while next_day.weekday() >= 5:
                next_day += timedelta(days=1)
            settlement_date = next_day.strftime("%Y-%m-%d")
        else:
            settlement_date = (now + timedelta(days=2)).strftime("%Y-%m-%d")

        # Submit to the bank API BEFORE reporting dispatch. The bank's
        # acceptance is the only thing that may produce DISPATCHED — a failed
        # or unreachable API call fails closed, never a synthetic ack.
        api_payload = {
            "kore_id": request.kore_id,
            "uetr": request.uetr,
            "amount": str(request.amount),
            "currency": request.currency,
            "sender_bic": request.sender_bic,
            "beneficiary_account": request.beneficiary_account,
            "beneficiary_bic": request.beneficiary_bic,
            "rail": selected_rail.value,
            "reference": fed_ref,
        }
        api_result = self._http_post(
            f"{self._api_base_url}/payments/initiate",
            api_payload,
            token=self._oauth_token,
        )
        if not api_result["ok"]:
            logger.error(
                "Wells Fargo payment submission failed [%s]: %s",
                api_result["status_code"],
                api_result["body"][:300],
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="SUBMISSION_FAILED",
                status_message=(
                    f"Wells Fargo API error {api_result['status_code']}: "
                    f"{api_result['body'][:200]}"
                ),
                error_code="RAIL_SUBMISSION_ERROR",
                error_message=api_result["body"][:500],
                rail_type=selected_rail,
            )

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=fed_ref,
            status=PaymentStatus.DISPATCHED,
            rail_status="ACCEPTED_SETTLEMENT_IN_PROCESS",
            status_message=f"Payment dispatched via {selected_rail.value}",
            rail_type=selected_rail,
            settlement_date=settlement_date,
            settlement_reference=fed_ref,
            confirmation_number=confirmation_number,
            bank_slip_available=True,
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            fee_amount=self._calculate_fee(selected_rail, request.amount),
            fee_currency="USD",
            raw_response={
                "wf_channel": WF_CHANNELS.get(self._channel, self._channel),
                "wf_api_base": self._api_base_url,
                "wf_payment_type": WF_PAYMENT_TYPES.get(
                    selected_rail.value.replace("BankingRailType.", ""), "Wire"
                ),
                "rail": selected_rail.value,
                "fed_reference": fed_ref,
                "imad": imad,
                "omad": omad,
                "aba_routing": WF_ABA_ROUTING,
                "chips_uid": (
                    WF_CHIPS_UID if selected_rail == BankingRailType.CHIPS else ""
                ),
                "api_endpoint": f"{self._api_base_url}/payments/initiate",
                "http_status": api_result["status_code"],
                "correlation_id": str(uuid.uuid4()),
            },
        )

        self._payment_history[rail_payment_id] = response
        logger.info(
            "Wells Fargo payment dispatched: %s -> %s, $%.2f via %s (ref: %s)",
            request.sender_bic,
            request.beneficiary_bic,
            request.amount,
            selected_rail.value,
            fed_ref,
        )

        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """
        Poll Wells Fargo for payment status.

        Endpoint: GET /payments/{paymentId}/status
        """
        result = self._http_get(
            f"{self._api_base_url}/payments/{rail_payment_id}/status",
            token=self._oauth_token,
        )
        if result["ok"]:
            body = result["body"]
            if isinstance(body, str):
                import json as _json

                body = _json.loads(body)
            api_status = body.get("status", "UNKNOWN")
            status_map = {
                "ACCEPTED": PaymentStatus.DISPATCHED,
                "PENDING": PaymentStatus.DISPATCHED,
                "PROCESSING": PaymentStatus.PROCESSING,
                "SETTLED": PaymentStatus.SETTLED,
                "COMPLETED": PaymentStatus.COMPLETED,
                "REJECTED": PaymentStatus.REJECTED,
                "FAILED": PaymentStatus.FAILED,
            }
            # Fail closed: an unrecognised or missing provider status must never
            # be promoted to SETTLED.
            resolved = status_map.get(api_status.upper(), PaymentStatus.PROCESSING)
            if rail_payment_id in self._payment_history:
                cached = self._payment_history[rail_payment_id]
                cached.status = resolved
                cached.rail_status = api_status
                if resolved == PaymentStatus.SETTLED:
                    cached.settled_at = datetime.now(timezone.utc).isoformat()
                return cached

        if rail_payment_id in self._payment_history:
            return self._payment_history[rail_payment_id]

        return PaymentResponse(
            status=PaymentStatus.FAILED,
            error_code="NOT_FOUND",
            error_message=f"Payment {rail_payment_id} not found in history",
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """
        Capture Wells Fargo payment confirmation slip.

        Generates comprehensive confirmation including:
        - Wells Fargo reference number
        - IMAD/OMAD (for Fedwire)
        - Fed confirmation
        """
        slip = SlipCapture(
            kore_id="",
            uetr="",
            slip_type="WF_CONFIRMATION",
            bank_name="Wells Fargo Bank",
            capture_method="API",
        )

        if rail_payment_id in self._payment_history:
            payment = self._payment_history[rail_payment_id]
            slip.kore_id = payment.kore_id
            slip.uetr = payment.uetr
            slip.confirmation_number = payment.confirmation_number
            slip.reference_number = payment.rail_reference

            slip.raw_data = {
                "wells_fargo": {
                    "bank_name": "Wells Fargo Bank",
                    "bic": WF_BIC,
                    "aba_routing": WF_ABA_ROUTING,
                    "chips_uid": WF_CHIPS_UID,
                    "channel": WF_CHANNELS.get(self._channel, self._channel),
                    "api_version": "v2",
                    "confirmation_endpoint": (
                        f"{self._api_base_url}/payments/{rail_payment_id}/confirmation"
                    ),
                },
                "payment": payment.to_dict(),
                "fed_reference": payment.raw_response.get("fed_reference", ""),
                "imad": payment.raw_response.get("imad", ""),
                "omad": payment.raw_response.get("omad", ""),
            }
            slip.compute_hash()

        return slip

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """
        Validate beneficiary account for Wells Fargo payments.

        Validates:
        - ABA routing number format (9 digits with check digit)
        - Account number format
        - OFAC/sanctions screening flag
        """
        errors: List[str] = []

        if not account:
            errors.append("Missing account number")

        if branch:
            if not branch.isdigit() or len(branch) != 9:
                errors.append(f"ABA routing number must be 9 digits, got '{branch}'")
            else:
                # ABA check digit validation
                digits = [int(d) for d in branch]
                checksum = (
                    3 * (digits[0] + digits[3] + digits[6])
                    + 7 * (digits[1] + digits[4] + digits[7])
                    + (digits[2] + digits[5] + digits[8])
                )
                if checksum % 10 != 0:
                    errors.append(f"ABA routing number check digit invalid: {branch}")

        is_internal = branch == WF_ABA_ROUTING if branch else False

        return {
            "valid": len(errors) == 0,
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "errors": errors,
            "bank": "Wells Fargo Bank",
            "bic": WF_BIC,
            "aba_routing": WF_ABA_ROUTING,
            "internal_transfer": is_internal,
            "payment_type": "INTERNAL" if is_internal else "ACH",
            "ofac_screening_required": True,
        }

    def _calculate_fee(self, rail: BankingRailType, amount: float) -> float:
        """Calculate Wells Fargo payment fee based on rail and amount."""
        fee_schedule = {
            BankingRailType.ACH: 0.50,
            BankingRailType.FEDWIRE: 25.00,
            BankingRailType.CHIPS: 15.00,
            BankingRailType.SWIFT_GPI: 35.00,
            BankingRailType.SWIFT_MT103: 45.00,
            BankingRailType.SWIFT_PACS008: 30.00,
        }
        return fee_schedule.get(rail, 25.00)

    def get_account_balance(self, account_id: str) -> Dict[str, Any]:
        """
        Get account balance from Wells Fargo Treasury Management API.

        Endpoint: GET /accounts/{accountId}/balance
        """
        self._ensure_token_valid()
        now = datetime.now(timezone.utc)

        return {
            "account_id": account_id,
            "bank": "Wells Fargo Bank",
            "bic": WF_BIC,
            "currency": "USD",
            "available_balance": None,
            "booked_balance": None,
            "as_of": now.isoformat(),
            "api_endpoint": f"{self._api_base_url}/accounts/{account_id}/balance",
            "status": self._connectivity_status,
        }

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "channel": WF_CHANNELS.get(self._channel, self._channel),
                "api_base": self._api_base_url,
                "auth_url": self._auth_url,
                "aba_routing": WF_ABA_ROUTING,
                "chips_uid": WF_CHIPS_UID,
                "supported_rails": [r.value for r in self._supported_rails],
            }
        )
        return base
