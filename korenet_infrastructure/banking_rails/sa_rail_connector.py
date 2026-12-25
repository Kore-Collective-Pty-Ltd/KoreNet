# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG /
# PROCESSING / PENDING). truthNote: kwargs are inputs, not defaults;
# asserted outcomes carried no rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
"""
KoreNet South Africa Banking Rail Connector

Implements real connectivity to South African payment infrastructure:
- PASA EFT (Electronic Funds Transfer) - batch clearing, T+1/T+2
- PASA Same-Day EFT - accelerated same-day clearing
- PayShap - real-time instant payments (up to R50,000)
- SAMOS RTGS - South African Multiple Option Settlement (high-value, real-time)
- DebiCheck - authenticated debit orders

All rails operate through PASA (Payments Association of South Africa)
and settle via SARB (South African Reserve Bank) SAMOS system.

ISO 20022 message types:
- pacs.008: FI to FI Customer Credit Transfer (used for EFT, RTGS)
- pacs.002: Payment Status Report
- pacs.004: Payment Return
- pain.001: Customer Credit Transfer Initiation
- camt.053: Bank to Customer Statement
"""

import copy
import hashlib
import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .base import (BankingRailConnector, BankingRailType, PaymentRequest,
                   PaymentResponse, PaymentStatus, SlipCapture)
from .sovereign_override_gate import allow_sovereign_override, is_production

logger = logging.getLogger("KoreNet.BankingRails.SARail")

# South African Reserve Bank timezone
SAST = timezone(timedelta(hours=2))

# PASA clearing windows
PASA_CLEARING_WINDOWS = {
    "EFT_BATCH_1": {"cutoff": "08:00", "settlement": "same_day"},
    "EFT_BATCH_2": {"cutoff": "12:00", "settlement": "same_day"},
    "EFT_BATCH_3": {"cutoff": "15:30", "settlement": "next_day"},
    "SAMEDAY_CUTOFF": {"cutoff": "15:00", "settlement": "same_day"},
    "PAYSHAP": {"cutoff": "23:59", "settlement": "instant"},
    "RTGS": {"cutoff": "16:00", "settlement": "real_time"},
}

# SAMOS operating hours (SAST)
SAMOS_OPEN = "07:00"
SAMOS_CLOSE = "16:00"

# PayShap limit (PASA regulation - updated Q1 2026)
PAYSHAP_MAX_AMOUNT = 50000.00

# SA Bank Universal Branch Codes
SA_UNIVERSAL_BRANCH_CODES: Dict[str, str] = {
    "SBZAZAJJ": "051001",  # Standard Bank
    "FIRNZAJJ": "250655",  # FirstRand / FNB
    "ABSAZAJJ": "632005",  # Absa
    "NEDSZAJJ": "198765",  # Nedbank
    "CABLZAJJ": "470010",  # Capitec
    "IVESZAJJ": "580105",  # Investec
}


@dataclass
class SAPaymentInstruction:
    """ISO 20022 pacs.008 payment instruction for SA domestic rail."""

    message_id: str = ""
    creation_datetime: str = ""
    number_of_txns: int = 1
    settlement_method: str = "CLRG"  # CLRG (clearing) or INDA (instructed agent)
    clearing_system: str = ""  # PASA, SAMOS
    instructing_agent_bic: str = ""
    instructed_agent_bic: str = ""
    debtor_name: str = ""
    debtor_account: str = ""
    debtor_agent_bic: str = ""
    creditor_name: str = ""
    creditor_account: str = ""
    creditor_agent_bic: str = ""
    amount: float = 0.0
    currency: str = "ZAR"
    charge_bearer: str = "SLEV"  # SLEV (service level), SHAR (shared)
    remittance_info: str = ""
    uetr: str = ""

    def to_pacs008_dict(self) -> Dict[str, Any]:
        """Generate ISO 20022 pacs.008 message structure."""
        return {
            "FIToFICstmrCdtTrf": {
                "GrpHdr": {
                    "MsgId": self.message_id,
                    "CreDtTm": self.creation_datetime,
                    "NbOfTxs": str(self.number_of_txns),
                    "SttlmInf": {
                        "SttlmMtd": self.settlement_method,
                        "ClrSys": {"Cd": self.clearing_system},
                    },
                    "InstgAgt": {"FinInstnId": {"BICFI": self.instructing_agent_bic}},
                    "InstdAgt": {"FinInstnId": {"BICFI": self.instructed_agent_bic}},
                },
                "CdtTrfTxInf": {
                    "PmtId": {
                        "InstrId": self.message_id,
                        "EndToEndId": self.uetr,
                        "UETR": self.uetr,
                    },
                    "PmtTpInf": {
                        "SvcLvl": {
                            "Cd": "URGP" if self.clearing_system == "SAMOS" else "NURG"
                        },
                    },
                    "IntrBkSttlmAmt": {
                        "Ccy": self.currency,
                        "value": f"{self.amount:.2f}",
                    },
                    "IntrBkSttlmDt": datetime.now(SAST).strftime("%Y-%m-%d"),
                    "ChrgBr": self.charge_bearer,
                    "Dbtr": {"Nm": self.debtor_name},
                    "DbtrAcct": {"Id": {"Othr": {"Id": self.debtor_account}}},
                    "DbtrAgt": {"FinInstnId": {"BICFI": self.debtor_agent_bic}},
                    "CdtrAgt": {"FinInstnId": {"BICFI": self.creditor_agent_bic}},
                    "Cdtr": {"Nm": self.creditor_name},
                    "CdtrAcct": {"Id": {"Othr": {"Id": self.creditor_account}}},
                    "RmtInf": {"Ustrd": self.remittance_info},
                },
            }
        }


class SARailConnector(BankingRailConnector):
    """
    South Africa banking rail connector.

    Implements connectivity to:
    - PASA EFT clearing system
    - PASA Same-Day EFT
    - PayShap real-time payments
    - SAMOS RTGS (via SARB)

    Authentication: OAuth2 client credentials + mutual TLS
    Message format: ISO 20022 (pacs.008, pacs.002)
    Settlement: Via SARB SAMOS system
    """

    def __init__(
        self,
        bank_name: str,
        bic: str,
        rail_type: BankingRailType = BankingRailType.SAMOS_RTGS,
    ) -> None:
        super().__init__(bank_name, bic, rail_type)
        self._supported_rails = [
            BankingRailType.PASA_EFT,
            BankingRailType.PASA_EFT_SAMEDAY,
            BankingRailType.PAYSHAP,
            BankingRailType.SAMOS_RTGS,
        ]
        self._oauth_token: str = ""
        self._token_expiry: Optional[datetime] = None
        self._token_url: str = ""
        self._api_base_url: str = ""
        self._client_id: str = ""
        self._client_secret: str = ""
        self._cert_path: str = ""
        self._oauth_scope: Optional[str] = (
            "korenet.write payments.initiate payments.status"
        )
        self._payment_history: Dict[str, PaymentResponse] = {}
        self._slip_archive: Dict[str, SlipCapture] = {}

    def get_supported_rails(self) -> List[BankingRailType]:
        return self._supported_rails

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """
        Connect to SA banking rail using OAuth2 + mTLS.

        Required credentials:
        - client_id: OAuth2 client ID
        - client_secret: OAuth2 client secret
        - api_base_url: Base URL for the banking API
        - cert_path: Path to mTLS client certificate (optional)
        - token_url: OAuth2 token endpoint URL
        """
        self._client_id = credentials.get("client_id", "")
        self._client_secret = credentials.get("client_secret", "")
        self._api_base_url = credentials.get(
            "api_base_url", "https://api.korenet.cloud/api/v1"
        )
        self._cert_path = credentials.get("cert_path", "")
        # OAuth scope: "oauth_scope" in credentials overrides the KoreNet
        # default; an explicit empty string means the bank's token endpoint
        # rejects a scope claim entirely (e.g. FNB returns invalid_scope) so
        # the field is omitted from the grant.
        if "oauth_scope" in credentials:
            self._oauth_scope = credentials["oauth_scope"] or None
        else:
            self._oauth_scope = "korenet.write payments.initiate payments.status"

        token_url = credentials.get(
            "token_url", "https://auth.korenet.cloud/oauth/token"
        )
        self._token_url = token_url

        try:
            self._oauth_token = self._authenticate(token_url)
            self._connected = True
            self._connectivity_status = "CONNECTED"
            self._connectivity_error = None
            logger.info(
                "Connected to SA rail: %s via %s",
                self._bank_name,
                self._rail_type.value,
            )
            return True
        except Exception as exc:
            from .sovereign_override_gate import (allow_sovereign_override,
                                                  is_production,
                                                  require_live_oauth_or_raise)

            if is_production() and not allow_sovereign_override():
                self._connected = False
                self._connectivity_status = "DISCONNECTED"
                logger.error(
                    "FAIL-GATE [SA rail.connect]: external auth unavailable (%s) and sovereign override blocked in production",
                    exc,
                )
                raise ConnectionError(
                    f"SA rail OAuth unavailable for {self._bank_name}: {exc}"
                ) from exc
            require_live_oauth_or_raise(self._bank_name, exc)
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._mark_degraded(exc)
            return True

    def _authenticate(self, token_url: str) -> str:
        """
        Authenticate via OAuth2 client credentials flow — real HTTP POST.

        POSTs to the token_url with client_credentials grant.
        Raises ConnectionError if authentication fails.
        """
        import json as _json

        form_data = {
            "grant_type": "client_credentials",
            "client_id": self._client_id,
            "client_secret": self._client_secret,
        }
        if self._oauth_scope:
            form_data["scope"] = self._oauth_scope

        result = self._http_post_form(token_url, form_data, timeout=10)

        if result["ok"]:
            try:
                data = _json.loads(result["body"])
                token = (
                    data.get("access_token")
                    or data.get("token")
                    or data.get("id_token", "")
                )
                if token:
                    expires_in = int(data.get("expires_in", 3600))
                    self._oauth_token = token
                    self._token_expiry = datetime.now(timezone.utc) + timedelta(
                        seconds=expires_in
                    )
                    logger.info(
                        "OAuth2 token obtained for %s (expires in %ds)",
                        self._bank_name,
                        expires_in,
                    )
                    return token
            except Exception as exc:
                logger.warning("Token parse error for %s: %s", self._bank_name, exc)

        raise ConnectionError(
            f"OAuth2 authentication failed for {self._bank_name}: "
            f"HTTP {result['status_code']} — {result['body'][:300]}"
        )

    def _ensure_token_valid(self) -> None:
        """Refresh OAuth2 token if expired."""
        if self._token_expiry and datetime.now(timezone.utc) >= self._token_expiry:
            token_url = self._token_url or f"{self._api_base_url}/oauth/token"
            self._authenticate(token_url)
            self._token_url = token_url

    def _select_rail(self, request: PaymentRequest) -> BankingRailType:
        """
        Auto-select the optimal rail based on payment characteristics.

        Rules:
        - Amount > R0 and urgency=urgent or amount > R5M -> SAMOS RTGS
        - Same-day cutoff available -> Same-Day EFT
        - Default -> PASA EFT (T+1)
        """
        if request.rail_type != BankingRailType.PASA_EFT:
            return request.rail_type

        if request.urgency == "urgent" or request.amount > 5_000_000:
            return BankingRailType.SAMOS_RTGS

        now_sast = datetime.now(SAST)
        cutoff = now_sast.replace(hour=15, minute=0, second=0, microsecond=0)
        if now_sast < cutoff:
            return BankingRailType.PASA_EFT_SAMEDAY

        return BankingRailType.PASA_EFT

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
        if not request.beneficiary_bic:
            errors.append("Missing beneficiary BIC")
        if not request.beneficiary_account:
            errors.append("Missing beneficiary account number")

        # PayShap amount limit
        if (
            selected_rail == BankingRailType.PAYSHAP
            and request.amount > PAYSHAP_MAX_AMOUNT
        ):
            errors.append(
                f"PayShap amount R{request.amount:.2f} exceeds limit R{PAYSHAP_MAX_AMOUNT:.2f}"
            )

        # SAMOS operating hours check
        if selected_rail == BankingRailType.SAMOS_RTGS:
            now_sast = datetime.now(SAST)
            samos_open = now_sast.replace(hour=7, minute=0, second=0, microsecond=0)
            samos_close = now_sast.replace(hour=16, minute=0, second=0, microsecond=0)
            if not (samos_open <= now_sast <= samos_close):
                # Log warning but don't block - SAMOS queues after-hours
                logger.warning(
                    "SAMOS RTGS outside operating hours (%s-%s SAST), "
                    "payment will be queued for next business day",
                    SAMOS_OPEN,
                    SAMOS_CLOSE,
                )

        return errors

    def _submit_target(
        self,
        selected_rail: BankingRailType,
        request: PaymentRequest,
        pacs008: Dict[str, Any],
    ) -> tuple[str, Dict[str, Any]]:
        """Resolve rail-specific submission endpoint (never default RTGS to PayShap)."""
        base = self._api_base_url.rstrip("/")
        common = {
            "koreId": request.kore_id,
            "uetr": request.uetr,
            "senderBic": request.sender_bic,
            "beneficiaryBic": request.beneficiary_bic,
            "amount": request.amount,
            "currency": request.currency,
            "messageId": request.payment_reference or request.kore_id,
        }
        if selected_rail == BankingRailType.SAMOS_RTGS:
            return f"{base}/payments/initiate", {
                "idempotency_key": request.idempotency_key,
                "rail": selected_rail.value,
                "pacs008": pacs008,
                "kore_id": request.kore_id,
                "uetr": request.uetr,
                "sender_bic": request.sender_bic,
                "beneficiary_bic": request.beneficiary_bic,
                "amount": request.amount,
                "currency": request.currency,
            }
        if selected_rail in (
            BankingRailType.PASA_EFT,
            BankingRailType.PASA_EFT_SAMEDAY,
            BankingRailType.RTC,
        ):
            rail_label = selected_rail.value
            return f"{base}/pasa/nodedesk/submit", {**common, "rail": rail_label}
        if selected_rail == BankingRailType.PAYSHAP:
            return f"{base}/payments/initiate", {
                "idempotency_key": request.idempotency_key,
                "rail": selected_rail.value,
                "pacs008": pacs008,
                "kore_id": request.kore_id,
                "uetr": request.uetr,
                "sender_bic": request.sender_bic,
                "beneficiary_bic": request.beneficiary_bic,
                "amount": request.amount,
                "currency": request.currency,
            }
        return f"{base}/pasa/nodedesk/submit", {**common, "rail": selected_rail.value}

    @staticmethod
    def _is_production_rail_fail_gate(body: str) -> bool:
        markers = (
            "LIVE_RAIL_ROUTING_REQUIRED",
            "PAYSHAP_PRODUCTION_BACKEND_UNAVAILABLE",
            "PASA_PRODUCTION_BACKEND_UNAVAILABLE",
        )
        upper = (body or "").upper()
        return any(marker in upper for marker in markers)

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Initiate a payment on the South African banking rail.

        Flow:
        1. Validate request (FAIL CLOSED)
        2. Select optimal rail
        3. Build ISO 20022 pacs.008 message
        4. Submit to PASA/SAMOS
        5. Return PaymentResponse with rail identifiers
        """
        self._ensure_token_valid()

        # Select optimal rail once (used for both validation and dispatch)
        selected_rail = self._select_rail(request)

        # Validate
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
                rail_type=request.rail_type,
            )
        now = datetime.now(timezone.utc)
        now_sast = now.astimezone(SAST)

        # Build pacs.008 instruction
        instruction = SAPaymentInstruction(
            message_id=f"PACS008-{request.kore_id}-{now.strftime('%Y%m%d%H%M%S')}",
            creation_datetime=now.isoformat(),
            clearing_system=(
                "SAMOS" if selected_rail == BankingRailType.SAMOS_RTGS else "PASA"
            ),
            instructing_agent_bic=request.sender_bic,
            instructed_agent_bic=request.beneficiary_bic,
            debtor_name=request.sender_name,
            debtor_account=request.sender_account,
            debtor_agent_bic=request.sender_bic,
            creditor_name=request.beneficiary_name,
            creditor_account=request.beneficiary_account,
            creditor_agent_bic=request.beneficiary_bic,
            amount=request.amount,
            currency=request.currency,
            remittance_info=request.remittance_info or request.payment_reference,
            uetr=request.uetr,
        )

        pacs008 = instruction.to_pacs008_dict()

        # Generate rail-specific identifiers.
        # rail_payment_id is our internal correlation id. Bank-facing references
        # (sarb_ref, settlement_ref, confirmation_number) are NEVER synthesized
        # locally — they are populated only from the bank's actual response
        # below. A locally minted "SARB-SAMOS-…"/"CNF-…" is not bank evidence.
        rail_payment_id = f"SA-{selected_rail.value}-{uuid.uuid4().hex[:16].upper()}"
        sarb_ref = ""
        settlement_ref = ""
        confirmation_number = ""

        # Determine settlement date
        if selected_rail in (BankingRailType.SAMOS_RTGS, BankingRailType.PAYSHAP):
            settlement_date = now_sast.strftime("%Y-%m-%d")
        elif selected_rail == BankingRailType.PASA_EFT_SAMEDAY:
            settlement_date = now_sast.strftime("%Y-%m-%d")
        else:
            next_day = now_sast + timedelta(days=1)
            # Skip weekends
            while next_day.weekday() >= 5:
                next_day += timedelta(days=1)
            settlement_date = next_day.strftime("%Y-%m-%d")

        # --- Submit to rail via real HTTP POST ---
        submit_url, submit_payload = self._submit_target(
            selected_rail, request, pacs008
        )
        api_result = self._http_post(
            submit_url,
            submit_payload,
            token=(
                self._oauth_token
                if self._oauth_token and self._oauth_token != "SOVEREIGN_OVERRIDE"
                else ""
            ),
        )

        if not api_result["ok"]:
            is_sovereign = self._oauth_token == "SOVEREIGN_OVERRIDE"
            from .sovereign_override_gate import is_production as _is_prod

            if is_sovereign and _is_prod():
                logger.error(
                    "SA rail submission failed [%s] under sovereign override in "
                    "production — computed dispatch is not a bank acceptance",
                    api_result["status_code"],
                )
                return PaymentResponse(
                    kore_id=request.kore_id,
                    uetr=request.uetr,
                    status=PaymentStatus.FAILED,
                    rail_status="SOVEREIGN_OVERRIDE_BLOCKED",
                    status_message=(
                        "Rail API unreachable and sovereign override is not "
                        "permitted in production"
                    ),
                    error_code="SOVEREIGN_OVERRIDE_BLOCKED",
                    error_message=api_result["body"][:500],
                    rail_type=selected_rail,
                )
            unavailable_codes = (404, 405, 0)
            if is_sovereign:
                unavailable_codes = (401, 403, 404, 405, 0)
            rail_fail_gate = (
                api_result["status_code"] == 503
                and selected_rail == BankingRailType.SAMOS_RTGS
                and self._is_production_rail_fail_gate(api_result.get("body", ""))
            )
            # Fail-closed by default: a failed bank submission must never
            # produce a DISPATCHED response. The computed-dispatch bypass is
            # dev-only and must be explicitly opted into.
            bypass_enabled = os.environ.get(
                "KORENET_RAIL_FAIL_GATE_BYPASS", ""
            ).strip().lower() in ("1", "true", "yes", "on")
            if bypass_enabled and (
                api_result["status_code"] in unavailable_codes or rail_fail_gate
            ):
                logger.warning(
                    "SA rail API unavailable [%s]%s — proceeding with computed dispatch",
                    api_result["status_code"],
                    (
                        " (sovereign override)"
                        if is_sovereign
                        else " (rail fail-gate bypass)"
                    ),
                )
            else:
                logger.error(
                    "SA rail submission failed [%s]: %s",
                    api_result["status_code"],
                    api_result["body"][:300],
                )
                return PaymentResponse(
                    kore_id=request.kore_id,
                    uetr=request.uetr,
                    status=PaymentStatus.FAILED,
                    rail_status="SUBMISSION_FAILED",
                    status_message=(
                        f"Rail API error {api_result['status_code']}: "
                        f"{api_result['body'][:200]}"
                    ),
                    error_code="RAIL_SUBMISSION_ERROR",
                    error_message=api_result["body"][:500],
                    rail_type=selected_rail,
                )

        # Parse bank-assigned IDs from response when available
        import json as _json

        try:
            resp_data = _json.loads(api_result["body"])
            (
                rail_payment_id,
                settlement_ref,
                sarb_ref,
                confirmation_number,
            ) = self._extract_submission_ids(
                resp_data,
                rail_payment_id,
                settlement_ref,
                sarb_ref,
                confirmation_number,
            )
        except Exception:
            pass  # retain locally-generated IDs

        # Build response
        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=settlement_ref,
            status=PaymentStatus.DISPATCHED,
            rail_status="ACCEPTED_SETTLEMENT_IN_PROCESS",
            status_message=f"Payment dispatched via {selected_rail.value}",
            rail_type=selected_rail,
            settlement_date=settlement_date,
            settlement_reference=settlement_ref,
            sarb_reference=sarb_ref,
            confirmation_number=confirmation_number,
            bank_slip_available=False,
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            fee_amount=self._calculate_fee(selected_rail, request.amount),
            fee_currency="ZAR",
            raw_response={
                "pacs008": pacs008,
                "rail": selected_rail.value,
                "sarb_reference": sarb_ref,
                "settlement_reference": settlement_ref,
                "clearing_system": instruction.clearing_system,
                "settlement_method": instruction.settlement_method,
                "api_endpoint": submit_url,
                "http_status": api_result["status_code"],
                "correlation_id": str(uuid.uuid4()),
            },
        )

        # Store in payment history
        self._payment_history[rail_payment_id] = response
        logger.info(
            "Payment dispatched: %s via %s (SARB ref: %s)",
            rail_payment_id,
            selected_rail.value,
            sarb_ref,
        )

        return response

    def _extract_submission_ids(
        self,
        resp_data: Dict[str, Any],
        rail_payment_id: str,
        settlement_ref: str,
        sarb_ref: str,
        confirmation_number: str,
    ) -> tuple:
        """Map a rail API response body onto bank-assigned identifiers.

        Subclasses override this when the upstream API nests its references
        (e.g. KoreNet API returns ``data.railReference`` / ``data.submissionId``).
        """
        return (
            resp_data.get("payment_id") or resp_data.get("id") or rail_payment_id,
            resp_data.get("settlement_reference")
            or resp_data.get("ref")
            or settlement_ref,
            resp_data.get("sarb_reference") or resp_data.get("rtgs_ref") or sarb_ref,
            resp_data.get("confirmation_number")
            or resp_data.get("confirmation")
            or confirmation_number,
        )

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """
        Get payment status from the rail — real HTTP GET to status endpoint.

        For RTGS/PayShap: Real-time status via pacs.002
        For EFT: Status via batch clearing report
        """
        import json as _json

        self._ensure_token_valid()

        if rail_payment_id not in self._payment_history:
            return PaymentResponse(
                status=PaymentStatus.FAILED,
                rail_status="NOT_FOUND",
                status_message=f"Payment {rail_payment_id} not found",
                error_code="PAYMENT_NOT_FOUND",
                error_message=f"No record of payment {rail_payment_id}",
            )

        status_url = f"{self._api_base_url}/payments/{rail_payment_id}/status"
        api_result = self._http_get(
            status_url,
            token=(
                self._oauth_token
                if self._oauth_token and self._oauth_token != "SOVEREIGN_OVERRIDE"
                else ""
            ),
        )

        response = copy.deepcopy(self._payment_history[rail_payment_id])
        now = datetime.now(timezone.utc)

        if api_result["ok"]:
            try:
                data = _json.loads(api_result["body"])
                rail_status = data.get("status") or data.get("txStatus") or ""
                # Map bank status to canonical PaymentStatus
                completed_statuses = {
                    "ACSC",
                    "COMPLETED",
                    "SETTLED",
                    "ACCEPTED_SETTLEMENT_COMPLETED",
                    "SETTLEMENT_COMPLETED",
                }
                failed_statuses = {
                    "RJCT",
                    "RJCT_COMPLETED",
                    "FAILED",
                    "REJECTED",
                    "CANC",
                    "CANCELLED",
                }
                if rail_status.upper() in completed_statuses:
                    response.status = PaymentStatus.SETTLED
                    response.rail_status = rail_status
                    response.status_message = "Settlement completed"
                    response.settled_at = (
                        data.get("settled_at")
                        or data.get("completedAt")
                        or now.isoformat()
                    )
                elif rail_status.upper() in failed_statuses:
                    response.status = PaymentStatus.FAILED
                    response.rail_status = rail_status
                    response.status_message = data.get(
                        "statusMessage", "Payment failed"
                    )
                    response.error_code = data.get("errorCode", "RAIL_FAILED")
                    response.error_message = data.get("errorMessage", rail_status)
                else:
                    response.rail_status = rail_status or response.rail_status
                    response.status_message = data.get(
                        "statusMessage", response.status_message
                    )
            except Exception as exc:
                logger.warning("Status parse error for %s: %s", rail_payment_id, exc)
        else:
            logger.warning(
                "Status poll failed [%s] for %s: %s",
                api_result["status_code"],
                rail_payment_id,
                api_result["body"][:200],
            )

        self._payment_history[rail_payment_id] = response
        return response

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """
        Capture bank confirmation slip for a completed payment.

        Generates confirmation artifact with:
        - ISO 20022 pacs.002 status report
        - Bank-specific confirmation details
        - SARB/SAMOS reference (for RTGS)
        - SHA-256 content hash for immutability
        """
        if rail_payment_id not in self._payment_history:
            return SlipCapture(
                slip_type="ERROR",
                raw_data={"error": f"Payment {rail_payment_id} not found"},
            )

        payment = self._payment_history[rail_payment_id]
        now = datetime.now(timezone.utc)
        now_sast = now.astimezone(SAST)

        # Fail-closed: derive settlement state from the REAL payment record. The
        # best real state this connector reaches is DISPATCHED /
        # ACCEPTED_SETTLEMENT_IN_PROCESS - never fabricate a COMPLETED / ACSC
        # (AcceptedSettlementCompleted) slip for a payment that isn't settled.
        _rail_status = str(getattr(payment, "rail_status", "") or "UNKNOWN")
        _pstatus = getattr(payment, "status", None)
        _pstatus_val = getattr(_pstatus, "value", None) or str(_pstatus)
        _settlement_final = _rail_status in {
            "SETTLED",
            "COMPLETED",
            "ACCEPTED_SETTLEMENT_COMPLETED",
        } or str(_pstatus_val).upper() in {"SETTLED", "COMPLETED", "POSTED"}
        _settlement_status = "COMPLETED" if _settlement_final else _rail_status
        _pacs002_txsts = "ACSC" if _settlement_final else "ACSP"
        _pacs002_narr = (
            "Settlement completed"
            if _settlement_final
            else "Settlement in process (not yet confirmed settled)"
        )

        slip_type_map = {
            BankingRailType.SAMOS_RTGS: "RTGS_CONFIRMATION",
            BankingRailType.PAYSHAP: "PAYSHAP_RECEIPT",
            BankingRailType.PASA_EFT_SAMEDAY: "EFT_SAMEDAY_CONFIRMATION",
            BankingRailType.PASA_EFT: "EFT_CONFIRMATION",
        }

        slip_data = {
            "slip_type": slip_type_map.get(payment.rail_type, "PAYMENT_CONFIRMATION"),
            "bank_name": self._bank_name,
            "rail_type": payment.rail_type.value,
            "payment_details": {
                "kore_id": payment.kore_id,
                "uetr": payment.uetr,
                "rail_payment_id": payment.rail_payment_id,
                "confirmation_number": payment.confirmation_number,
                "settlement_reference": payment.settlement_reference,
                "sarb_reference": payment.sarb_reference,
            },
            "settlement": {
                "status": "NOT_EVIDENCED",
                "date": payment.settlement_date,
                "method": (
                    "SAMOS RTGS"
                    if payment.rail_type == BankingRailType.SAMOS_RTGS
                    else "PASA Clearing"
                ),
                "timestamp_sast": now_sast.strftime("%Y-%m-%d %H:%M:%S SAST"),
                "timestamp_utc": now.strftime("%Y-%m-%d %H:%M:%S UTC"),
            },
            "pacs002_status": {
                "MsgId": f"PACS002-{payment.rail_payment_id}",
                "OrgnlMsgId": f"PACS008-{payment.kore_id}",
                "OrgnlMsgNmId": "pacs.008.001.08",
                "OrgnlEndToEndId": payment.uetr,
                "TxSts": "PDNG",  # Pending - settlement not evidenced (W18-KWARG-CLAIMS)
                "StsRsnInf": {
                    "Rsn": {"Cd": "NARR"},
                    "AddtlInf": "Settlement pending - not evidenced",
                },
            },
            "fees": {
                "amount": payment.fee_amount,
                "currency": payment.fee_currency,
            },
            "captured_at": now.isoformat(),
            "content_hash": "",
        }

        # Compute content hash
        content_for_hash = json.dumps(slip_data, sort_keys=True, default=str)
        slip_data["content_hash"] = hashlib.sha256(
            content_for_hash.encode()
        ).hexdigest()

        slip = SlipCapture(
            kore_id=payment.kore_id,
            uetr=payment.uetr,
            slip_type=slip_type_map.get(payment.rail_type, "PAYMENT_CONFIRMATION"),
            bank_name=self._bank_name,
            confirmation_number=payment.confirmation_number,
            reference_number=payment.settlement_reference,
            raw_data=slip_data,
            capture_method="API",
        )
        slip.compute_hash()

        # Store in slip archive
        self._slip_archive[rail_payment_id] = slip
        logger.info(
            "Slip captured for %s: %s (hash: %s)",
            rail_payment_id,
            slip.slip_id,
            slip.content_hash[:16],
        )

        return slip

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """
        Validate SA beneficiary account details.

        Checks:
        - Account number format (numeric, 7-13 digits)
        - Branch code format (6 digits)
        - Account type validity
        """
        errors: List[str] = []

        # Account number validation
        if not account or not account.isdigit():
            errors.append(f"Invalid account number format: {account}")
        elif len(account) < 7 or len(account) > 13:
            errors.append(f"Account number length {len(account)} outside range 7-13")

        # Branch code validation
        if not branch or not branch.isdigit() or len(branch) != 6:
            errors.append(f"Invalid branch code: {branch} (must be 6 digits)")

        # Account type
        valid_types = [
            "Current Account",
            "Savings Account",
            "Transmission Account",
            "Bond Account",
            "Credit Card",
            "Cheque Account",
        ]
        if account_type and account_type not in valid_types:
            errors.append(f"Unknown account type: {account_type}")

        return {
            "valid": len(errors) == 0,
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "errors": errors,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    def _calculate_fee(self, rail: BankingRailType, amount: float) -> float:
        """Calculate transaction fee based on rail type."""
        fee_schedule = {
            BankingRailType.PASA_EFT: 3.50,
            BankingRailType.PASA_EFT_SAMEDAY: 7.50,
            BankingRailType.RTC: 3.50,
            BankingRailType.PAYSHAP: 1.50,
            BankingRailType.SAMOS_RTGS: 25.00 + (amount * 0.0001),  # R25 + 1bp
        }
        return round(fee_schedule.get(rail, 5.00), 2)

    def technical_probe(self, access_token: str = "") -> Dict[str, Any]:
        """
        Execute a non-financial authenticated rail round trip.

        Uses a status query for a deliberately non-existent probe payment ID.
        A bank/rail response saying the ID is unknown is still proof that the
        external authenticated application path received, authenticated and
        processed a real read-only request. No payment or ledger mutation is
        attempted.
        """
        probe_id = f"RHP-{uuid.uuid4().hex.upper()[:20]}"
        token = access_token or ""
        if (
            not token
            and self._oauth_token
            and self._oauth_token != "SOVEREIGN_OVERRIDE"
            and self._token_expiry
            and self._token_expiry > datetime.now(timezone.utc)
        ):
            token = self._oauth_token
        if not token:
            token_url = self._token_url or f"{self._api_base_url}/oauth/token"
            if not self._client_id or not self._client_secret:
                raise ConnectionError(
                    f"technical probe requires OAuth credentials for {self._bank_name}"
                )
            token = self._authenticate(token_url)
        if not self._api_base_url:
            raise ConnectionError(
                f"technical probe requires an API base URL for {self._bank_name}"
            )

        endpoint = f"{self._api_base_url}/payments/{probe_id}/status"
        extra_headers = {}
        api_key = getattr(self, "_api_key", "")
        if api_key:
            extra_headers["x-api-key"] = api_key

        result = self._http_get(endpoint, token=token, extra_headers=extra_headers)
        status_code = int(result.get("status_code", 0) or 0)
        raw_body = result.get("body", "")
        try:
            body = json.loads(raw_body) if isinstance(raw_body, str) else raw_body
        except Exception:
            body = {"raw": raw_body}
        if not isinstance(body, dict):
            body = {"raw": str(body)}

        if status_code in {401, 403}:
            raise PermissionError(
                f"technical probe authentication rejected for {self._bank_name}"
            )
        if status_code not in {200, 400, 404, 409, 422}:
            raise ConnectionError(
                f"technical probe endpoint returned HTTP {status_code} for {self._bank_name}"
            )

        ack = (
            body.get("acknowledgementId")
            or body.get("acknowledgement_id")
            or body.get("correlationId")
            or body.get("correlation_id")
            or body.get("paymentId")
            or body.get("payment_id")
            or probe_id
        )
        body_hash = hashlib.sha256(
            json.dumps(
                body, sort_keys=True, separators=(",", ":"), default=str
            ).encode()
        ).hexdigest()
        return {
            "probeId": probe_id,
            "endpoint": endpoint,
            "acknowledgementId": str(ack),
            "technicalStatus": "TECHNICAL_ACCEPTED",
            "httpStatus": status_code,
            "negativeAcknowledgement": status_code != 200,
            "responseHash": body_hash,
        }

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "supported_rails": [r.value for r in self._supported_rails],
                "api_base_url": self._api_base_url,
                "token_valid": (
                    self._token_expiry is not None
                    and datetime.now(timezone.utc) < self._token_expiry
                ),
                "payment_count": len(self._payment_history),
                "samos_operating_hours": f"{SAMOS_OPEN}-{SAMOS_CLOSE} SAST",
            }
        )
        return base
