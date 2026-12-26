# W17-TRUTH: bank-side posting/ack claims in this module are only emitted
# with upstream evidence — a posting is claimed POSTED only on an explicit
# upstream success response; an ack only when bank-issued evidence matches
# the instruction. Ambiguous outcomes raise rather than fabricate.
"""
KoreNet bank-side settlement extension.

Mirrors the Stp.Module fleet bindings (Stp.Module/Fleet/FleetBankSideSettlement.cs)
for the monolith payment pipeline (services/interceptor.py):

    presettlement  — every payment is presettled from the infinity facility
                     onto the bank's OWN ledger before dispatch, in channel
                     order:
                       1. CORE_BANKING → CoreBanking.Connectors
                          /api/v1/connectors/{id}/posting/execute (then the
                          OB gateway path) with an application-level LICK
                          signature over the pipe-delimited posting payload
                          (Common.Fabric.Security.LickSigner contract).
                       2. BANK_GL      → configured generic bank-side GL seam.
                       3. KORECHAIN_DLT→ DLT failover when both bank seams
                          refuse definitively before posting.
                     An indeterminate outcome (PENDING/HELD/5xx/409/transport)
                     raises — never fails over, never double-posts.

    bank ack       — FINAL on external bank rails requires bank-issued ack
                     evidence (pain.002 / camt.054 / MT910 / camt.029 / gpi
                     via the inward-confirmation-ingestor shape) matching
                     paymentId + amount + currency + (beneficiary+destination
                     OR UETR). No ack and no external settlement → the payment
                     stays presettled in POST_SETTLEMENT_MONITORING.

    orchestration  — Eternal Dragon Kingdom + Emperor Satoshi are assigned
                     on EVERY payment; delivered via the settlement event
                     bus always, plus a directed agent-bus notify when
                     KORENET_SETTLEMENT_ORCHESTRATOR_URL is set.

Honesty rules (identical to the STP bindings):
  - a posting/ack/orchestration is only claimed with upstream evidence;
  - transport ambiguity never fabricates an outcome;
  - KORECHAIN_DLT presettlements are NEVER auto-reversed (a chain reversal
    is a treasury operation).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Protocol

logger = logging.getLogger("KoreNet.BankSideSettlement")

# ---------------------------------------------------------------------------
# Operation kinds (StpOpKinds parity)
# ---------------------------------------------------------------------------

PRESERTTLEMENT = "PRESERTTLEMENT"
BANK_CREDIT = "BANK_CREDIT"
PRESERTTLEMENT_RELEASE = "PRESERTTLEMENT_RELEASE"

SOVEREIGN_ORCHESTRATORS = ["eternal-dragon-kingdom", "emperor-satoshi"]

# Evidence classes that count as genuinely bank-issued (ingestor parity).
_BANK_ISSUED_EVIDENCE_CLASSES = {
    "destination_posting",
    "rail_settlement",
    "beneficiary_credit",
    "end_to_end",
}


class PresettlementError(RuntimeError):
    """Presettlement could not be posted on any channel — fail closed."""


class IndeterminatePostingError(RuntimeError):
    """A bank-side posting may still complete — never fail over from this."""


# ---------------------------------------------------------------------------
# Models (BankSidePostingReceipt / BankAckEvidence parity)
# ---------------------------------------------------------------------------


@dataclass
class SettlementInstruction:
    """The fields the bank-side extension needs for one payment."""

    payment_id: str
    uetr: str
    amount: float
    currency: str
    beneficiary_account: str
    beneficiary_name: str = ""
    correlation_id: str = ""
    idempotency_key: str = ""
    routing: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.idempotency_key:
            self.idempotency_key = self.payment_id
        if not self.correlation_id:
            self.correlation_id = self.payment_id


@dataclass
class BankSidePostingReceipt:
    posting_id: str
    kind: str
    channel: str
    reference: str
    facility_account_id: str = ""
    settlement_account_id: str = ""


@dataclass
class BankAckEvidence:
    payment_id: str
    bank_reference: str
    channel: str
    amount: Optional[Decimal] = None
    currency: Optional[str] = None
    beneficiary_id: Optional[str] = None
    destination_address: Optional[str] = None
    acknowledged_at: Optional[str] = None
    evidence_hash: Optional[str] = None
    uetr: Optional[str] = None
    bank_issued: bool = False
    verified: bool = True

    def matches(self, ins: SettlementInstruction) -> bool:
        """Mirrors BankAckEvidence.MatchesTransfer: Correlates (null fields
        neither prove nor disprove) AND amount+currency asserted equal, AND
        EITHER beneficiary+destination asserted equal OR UETR asserted equal."""
        if not self.bank_issued or not self.verified:
            return False
        if self.payment_id != ins.payment_id:
            return False
        amount = Decimal(str(ins.amount))
        # Correlates — null fields are "not asserted"
        if self.amount is not None and self.amount != amount:
            return False
        if self.currency is not None and self.currency.upper() != ins.currency.upper():
            return False
        if (
            self.beneficiary_id is not None
            and self.beneficiary_id != ins.routing.get("beneficiaryId", "")
        ):
            return False
        if (
            self.destination_address is not None
            and self.destination_address != ins.beneficiary_account
        ):
            return False
        # MatchesTransfer — amount + currency are required assertions
        if self.amount is None or self.amount != amount:
            return False
        if self.currency is None or self.currency.upper() != ins.currency.upper():
            return False
        beneficiary_ok = (
            self.beneficiary_id is not None
            and self.destination_address is not None
            and self.beneficiary_id == ins.routing.get("beneficiaryId", "")
            and self.destination_address == ins.beneficiary_account
        )
        uetr_ok = bool(self.uetr) and bool(ins.uetr) and self.uetr == ins.uetr
        return beneficiary_ok or uetr_ok


# ---------------------------------------------------------------------------
# LICK signing — Common.Fabric.Security.LickSigner contract:
#   HMAC-SHA256(key, canonical + "\n" + unixTs) hex-lower.
#   canonical = JSON re-serialization when payload parses as JSON else trim.
#   key = base64 decode attempt, UTF-8 fallback (same as FleetHttp).
# ---------------------------------------------------------------------------


def _lick_key_bytes() -> Optional[bytes]:
    secret = (
        os.environ.get("KORENET_BANKSIDE_LICK_HMAC_KEY")
        or os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("LICK__HmacKey")
        or os.environ.get("LICK_HMAC_KEY")
        or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_SECRET")
    )
    if not secret:
        return None
    # Mirror the bank-core-gateway verifier: base64-decode only when the
    # secret is well-formed base64, otherwise use the raw UTF-8 bytes.
    if len(secret) % 4 == 0 and re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", secret):
        return base64.b64decode(secret)
    return secret.encode("utf-8")


def _canonicalize_lick(payload: str) -> str:
    if not payload or not payload.strip():
        return ""
    try:
        return json.dumps(json.loads(payload), separators=(",", ":"))
    except Exception:
        return payload.strip()


def sign_lick_payload(payload: str, ts: int, key: Optional[bytes] = None) -> Optional[str]:
    key = key if key is not None else _lick_key_bytes()
    if key is None:
        return None
    canonical = _canonicalize_lick(payload)
    return hmac.new(key, f"{canonical}\n{ts}".encode("utf-8"), hashlib.sha256).hexdigest()


def _python_number(value: float) -> str:
    """Decimal-normalized fixed-point form — mirrors the bank-core-gateway
    ``_dec_str`` canonicalization (Decimal(str(v)).normalize(), format 'f')
    so the LICK signature payload matches what the verifier recomputes."""
    return format(Decimal(str(float(value))).normalize(), "f")


def _value_date_o(dt: datetime) -> str:
    """.NET DateTime 'O' round-trip format for a UTC instant (7 frac digits + Z)."""
    return (
        dt.strftime("%Y-%m-%dT%H:%M:%S.")
        + f"{dt.microsecond * 10:07d}Z"
    )


# ---------------------------------------------------------------------------
# Fleet bindings
# ---------------------------------------------------------------------------


class BankSideSettlementService:
    """Bank-side presettlement / ack / orchestration for the interceptor.

    All endpoints optional; ``enabled`` is true when at least one posting
    channel is configured. Construct via ``from_env()`` for fleet wiring or
    directly with fakes in tests.
    """

    def __init__(
        self,
        core_banking_connectors_url: str = "",
        bank_side_connector_id: str = "",
        bank_side_gl_endpoint: str = "",
        korechain_settlement_url: str = "",
        bank_ack_evidence_url: str = "",
        settlement_orchestrator_url: str = "",
        facility_account_id: str = "",
        settlement_in_transit_account_id: str = "",
        dlt_presettlement_asset: str = "KUSD",
        timeout_secs: float = 15.0,
    ) -> None:
        self.connectors_url = core_banking_connectors_url.rstrip("/")
        self.connector_id = bank_side_connector_id
        self.gl_endpoint = bank_side_gl_endpoint
        self.korechain_url = korechain_settlement_url.rstrip("/")
        self.ack_url = bank_ack_evidence_url
        self.orchestrator_url = settlement_orchestrator_url
        self.facility_account = facility_account_id or "infinity-nostro-facility"
        self.transit_account = settlement_in_transit_account_id or "settlement-in-transit"
        self.dlt_asset = dlt_presettlement_asset
        self.timeout = timeout_secs
        self._verified_acks: Dict[str, BankAckEvidence] = {}
        self._lick_key = _lick_key_bytes()

    @classmethod
    def from_env(cls) -> "BankSideSettlementService":
        return cls(
            core_banking_connectors_url=os.environ.get(
                "KORENET_BANKSIDE_CORE_CONNECTORS_URL", ""
            ),
            bank_side_connector_id=os.environ.get(
                "KORENET_BANKSIDE_CONNECTOR_ID", ""
            ),
            bank_side_gl_endpoint=os.environ.get("KORENET_BANKSIDE_GL_ENDPOINT", ""),
            korechain_settlement_url=os.environ.get(
                "KORENET_BANKSIDE_KORECHAIN_URL", ""
            ),
            bank_ack_evidence_url=os.environ.get("KORENET_BANKSIDE_ACK_URL", ""),
            settlement_orchestrator_url=os.environ.get(
                "KORENET_SETTLEMENT_ORCHESTRATOR_URL", ""
            ),
            facility_account_id=os.environ.get(
                "KORENET_BANKSIDE_FACILITY_ACCOUNT", ""
            ),
            settlement_in_transit_account_id=os.environ.get(
                "KORENET_BANKSIDE_TRANSIT_ACCOUNT", ""
            ),
            dlt_presettlement_asset=os.environ.get(
                "KORENET_BANKSIDE_DLT_ASSET", "KUSD"
            ),
        )

    @property
    def enabled(self) -> bool:
        return bool(self.connectors_url or self.gl_endpoint or self.korechain_url)

    # -- HTTP helpers ---------------------------------------------------------

    def _post_json_status(self, url: str, payload: Dict[str, Any], ins: SettlementInstruction):
        body = json.dumps(payload, separators=(",", ":"))
        req = urllib.request.Request(
            url,
            data=body.encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "x-correlation-id": ins.correlation_id,
                "x-idempotency-key": ins.idempotency_key,
            },
        )
        ts = int(datetime.now(timezone.utc).timestamp())
        sig = sign_lick_payload(body, ts, self._lick_key)
        if sig is not None:
            req.add_header("x-lick-ts", str(ts))
            req.add_header("x-lick-sig", sig)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8") or "{}"
                try:
                    return json.loads(raw), resp.status
                except Exception:
                    return {"_raw": raw}, resp.status
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace") or "{}"
            try:
                return json.loads(raw), exc.code
            except Exception:
                return {"_raw": raw}, exc.code

    # -- bank-side posting ----------------------------------------------------

    def _bank_account(self, ins: SettlementInstruction, attr: str, fallback: str) -> str:
        return ins.routing.get(attr) or fallback

    def presettle(self, ins: SettlementInstruction) -> BankSidePostingReceipt:
        """Post facility → settlement-in-transit on the bank's own ledger."""
        core = self._try_core_posting(
            ins,
            PRESERTTLEMENT,
            self._bank_account(ins, "bankFacilityAccountId", self.facility_account),
            self._bank_account(ins, "bankSettlementAccountId", self.transit_account),
        )
        if core is not None:
            return core
        if self.gl_endpoint:
            gl = self._try_gl_presettlement(ins)
            if gl is not None:
                return gl
        return self._post_dlt_presettlement(ins)

    def post_bank_credit(self, ins: SettlementInstruction, ack: BankAckEvidence) -> BankSidePostingReceipt:
        """After the bank ack: settlement-in-transit → beneficiary on the
        bank's own ledger; falls back to the ack-evidence channel."""
        core = self._try_core_posting(
            ins,
            BANK_CREDIT,
            self._bank_account(ins, "bankSettlementAccountId", self.transit_account),
            ins.beneficiary_account,
            ack=ack,
        )
        if core is not None:
            return core
        if not self.gl_endpoint:
            return BankSidePostingReceipt(
                posting_id=f"CREDIT-ACK-{ins.payment_id}",
                kind=BANK_CREDIT,
                channel="BANK_ACK_EVIDENCE",
                reference=ack.bank_reference,
            )
        payload = {
            "kind": BANK_CREDIT,
            "paymentId": ins.payment_id,
            "correlationId": ins.correlation_id,
            "idempotencyKey": f"{ins.idempotency_key}-credit",
            "amount": ins.amount,
            "currency": ins.currency,
            "bankReference": ack.bank_reference,
            "ackChannel": ack.channel,
            "acknowledgedAtUtc": ack.acknowledged_at,
            "facilityAccountId": self.facility_account,
            "settlementAccountId": self.transit_account,
            "beneficiaryAccount": ins.beneficiary_account,
            "creditorAgentBic": ins.routing.get("creditorAgentBic", ""),
        }
        doc, status = self._post_json_status(self.gl_endpoint, payload, ins)
        if not (200 <= status < 300):
            raise IndeterminatePostingError(
                f"bank credit posting refused: HTTP {status}"
            )
        reference = (
            _first_str(doc, "postingId", "posting_id", "entryId", "entry_id", "reference")
            or f"GL-CR-{ack.bank_reference}"
        )
        return BankSidePostingReceipt(
            posting_id=_first_str(doc, "postingId", "posting_id", "id") or reference,
            kind=BANK_CREDIT,
            channel="BANK_GL",
            reference=reference,
        )

    def release_presettlement(self, ins: SettlementInstruction) -> None:
        """Best-effort presettlement release on terminal failure. DLT
        presettlements are NEVER auto-reversed — treasury operation only."""
        try:
            self._try_core_posting(
                ins,
                PRESERTTLEMENT_RELEASE,
                self._bank_account(ins, "bankSettlementAccountId", self.transit_account),
                self._bank_account(ins, "bankFacilityAccountId", self.facility_account),
            )
        except Exception as exc:  # noqa: BLE001 - release is best-effort
            logger.warning("core-banking presettlement release failed for %s: %s", ins.payment_id, exc)
        if self.gl_endpoint:
            try:
                self._post_json_status(
                    self.gl_endpoint,
                    {
                        "kind": PRESERTTLEMENT_RELEASE,
                        "paymentId": ins.payment_id,
                        "correlationId": ins.correlation_id,
                        "idempotencyKey": f"{ins.idempotency_key}-presettle-release",
                        "amount": ins.amount,
                        "currency": ins.currency,
                    },
                    ins,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("presettlement release posting unreachable for %s: %s", ins.payment_id, exc)

    # -- core banking channel -------------------------------------------------

    def _try_core_posting(
        self,
        ins: SettlementInstruction,
        kind: str,
        account_id: str,
        counterparty_account: Optional[str],
        ack: Optional[BankAckEvidence] = None,
    ) -> Optional[BankSidePostingReceipt]:
        connector_id = ins.routing.get("coreBankingConnectorId") or self.connector_id
        if not connector_id or not self.connectors_url:
            return None

        base = self.connectors_url
        escaped = urllib.parse.quote(connector_id, safe="")
        urls = [
            f"{base}/api/v1/connectors/{escaped}/posting/execute",
            f"{base}/api/v1/gateway/core-banking/{escaped}/api/v1/postings/execute",
        ]

        posting_type = "DEBIT"
        operation = kind.lower()
        payment_identity = f"{ins.payment_id}:{operation}"
        execution_id = f"{ins.idempotency_key}-{operation}"
        reference = f"{kind}:{ins.payment_id}"
        remittance = f"{kind} {ins.payment_id} corr {ins.correlation_id}" + (
            f" bankRef {ack.bank_reference}" if ack else ""
        )
        authorized_by = "korenet-payment-interceptor"
        value_date = datetime.now(timezone.utc)
        amount_wire = _python_number(float(ins.amount))
        value_date_wire = _value_date_o(value_date)

        lick_ts = int(value_date.timestamp())
        lick_payload = "|".join(
            [
                account_id or "",
                amount_wire,
                ins.currency or "",
                posting_type,
                value_date_wire,
                reference,
                authorized_by,
                counterparty_account or "",
                ins.beneficiary_name or "",
                remittance,
                execution_id,
                ins.uetr or "",
            ]
        )
        lick_sig = sign_lick_payload(lick_payload, lick_ts, self._lick_key)
        if lick_sig is None:
            logger.warning(
                "core-banking posting %s for %s cannot be signed — channel unoperable",
                kind, ins.payment_id,
            )
            return None

        payload = {
            "accountId": account_id,
            "amount": float(ins.amount),
            "currency": ins.currency,
            "postingType": posting_type,
            "valueDate": value_date_wire,
            "reference": reference,
            "counterpartyAccount": counterparty_account,
            "counterpartyName": ins.beneficiary_name,
            "remittanceInfo": remittance,
            "bookingInstructionId": execution_id,
            "uetr": ins.uetr,
            "authorizedBy": authorized_by,
            "paymentId": payment_identity,
            "executionId": execution_id,
            "lickSignature": lick_sig,
            "lickTimestamp": lick_ts,
        }

        doc: Dict[str, Any] = {}
        status = 0
        responded = False
        for i, url in enumerate(urls):
            try:
                doc, status = self._post_json_status(url, payload, ins)
                responded = True
            except Exception as exc:  # noqa: BLE001 - transport failure is indeterminate
                # A transport error may mean the posting reached the bank —
                # never try the second surface (double-post risk). Indeterminate.
                raise IndeterminatePostingError(
                    f"core-banking posting {kind} for {ins.payment_id} unreachable on {connector_id}: {exc}"
                ) from exc
            if status == 404 and i < len(urls) - 1:
                logger.info(
                    "connector %s not in the registry — trying OB gateway path for %s",
                    connector_id, ins.payment_id,
                )
                continue
            break
        if not responded:
            return None

        state = (_first_str(doc, "postingState", "posting_state", "state") or "UNKNOWN").upper()
        reason = _first_str(doc, "rejectReason", "errorCode", "errorMessage", "error")
        tx_id = _first_str(doc, "transactionId", "transaction_id", "postingId", "posting_id")
        success = doc.get("success") is True

        if not (200 <= status < 300):
            if _ambiguous_outcome(state, reason) or status == 409:
                raise IndeterminatePostingError(
                    f"core-banking posting {kind} for {ins.payment_id} indeterminate on {connector_id}: "
                    f"HTTP {status} {state} {reason}"
                )
            refused_before = status in (401, 403, 404)
            definitive_rejection = status in (400, 422) and state == "REJECTED"
            if refused_before or definitive_rejection:
                logger.warning(
                    "core-banking posting %s for %s refused before posting: HTTP %s %s %s — next channel",
                    kind, ins.payment_id, status, state, reason,
                )
                return None
            raise IndeterminatePostingError(
                f"core-banking posting {kind} for {ins.payment_id} indeterminate on {connector_id}: "
                f"HTTP {status} {state} {reason}"
            )

        if success and state == "POSTED":
            logger.info(
                "%s for %s POSTED on bank core %s (tx %s)",
                kind, ins.payment_id, connector_id, tx_id,
            )
            return BankSidePostingReceipt(
                posting_id=tx_id or f"{kind}-{ins.payment_id}",
                kind=kind,
                channel=f"CORE_BANKING:{connector_id}",
                reference=tx_id or f"{kind}:{ins.payment_id}",
                facility_account_id=self.facility_account,
                settlement_account_id=self.transit_account,
            )

        if _ambiguous_outcome(state, reason):
            raise IndeterminatePostingError(
                f"core-banking posting {kind} for {ins.payment_id} indeterminate on {connector_id}: {state} {reason}"
            )
        if not success or state == "REJECTED":
            logger.warning(
                "core-banking posting %s for %s refused by %s: %s %s",
                kind, ins.payment_id, connector_id, state, reason,
            )
            return None
        raise IndeterminatePostingError(
            f"core-banking posting {kind} for {ins.payment_id} unproven on {connector_id}: {state} {reason}"
        )

    def _try_gl_presettlement(self, ins: SettlementInstruction) -> Optional[BankSidePostingReceipt]:
        payload = {
            "kind": PRESERTTLEMENT,
            "paymentId": ins.payment_id,
            "correlationId": ins.correlation_id,
            "idempotencyKey": f"{ins.idempotency_key}-presettle",
            "amount": ins.amount,
            "currency": ins.currency,
            "facilityAccountId": self.facility_account,
            "settlementAccountId": self.transit_account,
            "debtorAgentBic": ins.routing.get("debtorAgentBic", ""),
            "creditorAgentBic": ins.routing.get("creditorAgentBic", ""),
            "beneficiaryAccount": ins.beneficiary_account,
        }
        try:
            doc, status = self._post_json_status(self.gl_endpoint, payload, ins)
        except Exception as exc:  # noqa: BLE001
            raise IndeterminatePostingError(
                f"bank-side GL presettlement for {ins.payment_id} indeterminate — not failing over"
            ) from exc

        state = (_first_str(doc, "postingState", "posting_state", "state") or "").upper()
        reason = _first_str(doc, "rejectReason", "errorCode", "errorMessage", "error")
        posting_id = _first_str(doc, "postingId", "posting_id", "id", "transactionId", "transaction_id")
        reference = _first_str(doc, "entryId", "entry_id", "reference", "postingId", "posting_id", "transactionId", "transaction_id")
        success = doc.get("success") is True
        success_false = doc.get("success") is False

        if _ambiguous_outcome(state, reason) or status == 409:
            raise IndeterminatePostingError(
                f"bank-side GL presettlement for {ins.payment_id} indeterminate: HTTP {status} {state} {reason}"
            )

        if not (200 <= status < 300):
            refused_before = status in (401, 403, 404)
            definitive_rejection = status in (400, 422) and state == "REJECTED" and not posting_id and not reference
            if not refused_before and not definitive_rejection:
                raise IndeterminatePostingError(
                    f"bank-side GL presettlement for {ins.payment_id} indeterminate: HTTP {status} {state} {reason}"
                )
            logger.warning(
                "bank-side GL presettlement definitively refused before posting for %s: HTTP %s %s %s — failing over to DLT",
                ins.payment_id, status, state, reason,
            )
            return None

        rejected = success_false or state == "REJECTED"
        if rejected:
            if posting_id or reference:
                raise IndeterminatePostingError(
                    f"bank-side GL presettlement for {ins.payment_id} contradictory: rejected with posting evidence"
                )
            logger.warning(
                "bank-side GL presettlement definitively rejected for %s: %s %s — failing over to DLT",
                ins.payment_id, state, reason,
            )
            return None

        unrecognized = bool(state) and state != "POSTED"
        posted = success or state == "POSTED" or bool(posting_id) or bool(reference)
        if unrecognized or not posted:
            raise IndeterminatePostingError(
                f"bank-side GL presettlement for {ins.payment_id} unproven: state {state or 'absent'}"
            )
        if not posting_id and not reference:
            raise IndeterminatePostingError(
                f"bank-side GL presettlement for {ins.payment_id} claimed success without a posting reference"
            )
        return BankSidePostingReceipt(
            posting_id=posting_id or reference,
            kind=PRESERTTLEMENT,
            channel="BANK_GL",
            reference=reference or posting_id,
            facility_account_id=self.facility_account,
            settlement_account_id=self.transit_account,
        )

    def _post_dlt_presettlement(self, ins: SettlementInstruction) -> BankSidePostingReceipt:
        if not self.korechain_url:
            raise PresettlementError(
                f"presettlement for {ins.payment_id} failed: no bank-side channel operable "
                "(core banking unconfigured/refused, no GL endpoint, no KoreChain DLT URL)"
            )
        url = f"{self.korechain_url}/api/v1/assets/{urllib.parse.quote(self.dlt_asset, safe='')}/transfer"
        payload = {
            "from_holder": self.facility_account,
            "to_holder": self.transit_account,
            "display_amount": repr(float(ins.amount)),
            "memo": f"PRESERTTLEMENT {ins.payment_id}",
        }
        try:
            doc, status = self._post_json_status(url, payload, ins)
        except Exception as exc:  # noqa: BLE001
            raise PresettlementError(
                f"DLT presettlement failover for {ins.payment_id} unreachable: {exc}"
            ) from exc
        if not (200 <= status < 300):
            raise PresettlementError(
                f"DLT presettlement failover for {ins.payment_id} failed: HTTP {status}"
            )
        tx_ref = _first_str(doc, "transactionHash", "txHash", "tx_hash", "correlationId") or f"KORECHAIN-PRE-{self.dlt_asset}-{ins.payment_id}"
        logger.info(
            "presettlement for %s posted via KORECHAIN_DLT failover (asset %s, ref %s)",
            ins.payment_id, self.dlt_asset, tx_ref,
        )
        return BankSidePostingReceipt(
            posting_id=f"PRESERT-DLT-{ins.payment_id}",
            kind=PRESERTTLEMENT,
            channel="KORECHAIN_DLT",
            reference=tx_ref,
            facility_account_id=self.facility_account,
            settlement_account_id=self.transit_account,
        )

    # -- bank ack evidence ----------------------------------------------------

    def ingest_ack(self, evidence: Dict[str, Any]) -> BankAckEvidence:
        """Record bank-issued ack evidence supplied directly (API surface).
        Mirrors StoreBankAckSource.RecordAckAsync: bank-issued AND carrying
        an evidence reference are mandatory — self-asserted acks refused."""
        ack = _map_ack(evidence)
        if ack is None:
            raise ValueError("ack evidence missing bankReference/channel")
        if not ack.bank_issued or not ack.evidence_hash:
            raise ValueError(
                "bank ack evidence must be bank-issued and carry an evidence "
                "reference — self-asserted acks are refused"
            )
        ack.verified = True
        self._verified_acks[ack.payment_id] = ack
        return ack

    def fetch_ack(self, ins: SettlementInstruction) -> Optional[BankAckEvidence]:
        """Verified ack for the instruction: stored ingested evidence first,
        then the configured upstream evidence surface."""
        stored = self._verified_acks.get(ins.payment_id)
        if stored is not None and stored.matches(ins):
            return stored

        if not self.ack_url:
            return None
        url = (
            self.ack_url.replace("{paymentId}", urllib.parse.quote(ins.payment_id, safe=""))
            .replace("{koreId}", urllib.parse.quote(ins.payment_id, safe=""))
            .replace("{uetr}", urllib.parse.quote(ins.uetr or "", safe=""))
            .replace("{externalRef}", urllib.parse.quote(ins.uetr or "", safe=""))
        )
        try:
            req = urllib.request.Request(url, method="GET")
            ts = int(datetime.now(timezone.utc).timestamp())
            sig = sign_lick_payload("", ts, self._lick_key)
            if sig is not None:
                req.add_header("x-lick-ts", str(ts))
                req.add_header("x-lick-sig", sig)
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if resp.status != 200:
                    return None
                doc = json.loads(resp.read().decode("utf-8") or "{}")
        except Exception as exc:  # noqa: BLE001 - unreachable evidence is 'no ack'
            logger.warning("upstream bank-ack evidence unreachable for %s: %s", ins.payment_id, exc)
            return None

        ack = _map_ack(doc)
        if ack is None:
            return None
        # Never trust upstream verbatim — it must pass the same verification
        # (bank-issued + evidence reference) before it counts.
        if not ack.bank_issued or not ack.evidence_hash:
            return None
        ack.verified = True
        self._verified_acks[ack.payment_id] = ack
        return ack if ack.matches(ins) else None

    # -- settlement orchestrator agents ---------------------------------------

    def assign_orchestrators(self, ins: SettlementInstruction) -> Dict[str, Any]:
        """Eternal Dragon Kingdom + Emperor Satoshi on EVERY payment.
        EVENT_BUS always (recorded on the transaction); AGENT_BUS+EVENT_BUS
        when the orchestrator URL accepts the directive."""
        manifest = {
            "payment_id": ins.payment_id,
            "correlation_id": ins.correlation_id,
            "orchestrators": list(SOVEREIGN_ORCHESTRATORS),
            "delivery_mode": "EVENT_BUS",
        }
        if not self.orchestrator_url:
            return manifest
        payload = {
            "objective": f"Orchestrate settlement for payment {ins.payment_id} ({ins.amount} {ins.currency})",
            "correlation_id": ins.correlation_id,
            "steps": [
                {
                    "action": f"orchestrate-settlement:{ins.payment_id}",
                    "domain": "settlement",
                    "agent": agent,
                    "kind": "shadow",
                    "params": {
                        "paymentId": ins.payment_id,
                        "correlationId": ins.correlation_id,
                        "idempotencyKey": f"{ins.idempotency_key}-orchestrate",
                        "amount": ins.amount,
                        "currency": ins.currency,
                        "beneficiary": ins.routing.get("beneficiaryId", ""),
                        "destination": ins.beneficiary_account,
                    },
                }
                for agent in SOVEREIGN_ORCHESTRATORS
            ],
        }
        try:
            doc, status = self._post_json_status(self.orchestrator_url, payload, ins)
            if 200 <= status < 300:
                plan_id = doc.get("planId") if isinstance(doc, dict) else None
                manifest["delivery_mode"] = "AGENT_BUS+EVENT_BUS"
                if plan_id:
                    manifest["dragon_directive_ref"] = f"{plan_id}/eternal-dragon-kingdom"
                    manifest["satoshi_directive_ref"] = f"{plan_id}/emperor-satoshi"
            else:
                logger.warning(
                    "settlement orchestrator bus HTTP %s for %s — manifest still event-bus delivered",
                    status, ins.payment_id,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "settlement orchestrator bus unreachable for %s — manifest still event-bus delivered: %s",
                ins.payment_id, exc,
            )
        return manifest


# ---------------------------------------------------------------------------
# Ack evidence mapping — inward-confirmation-ingestor shape parity with
# FleetBankAckSource.MapAck.
# ---------------------------------------------------------------------------


def _first_str(doc: Dict[str, Any], *names: str) -> Optional[str]:
    for name in names:
        v = doc.get(name)
        if isinstance(v, str) and v:
            return v
    return None


def _first_dec(doc: Dict[str, Any], *names: str) -> Optional[Decimal]:
    for name in names:
        v = doc.get(name)
        if v is None:
            continue
        try:
            if isinstance(v, (int, float, str)):
                return Decimal(str(v))
        except (InvalidOperation, ValueError):
            continue
    return None


def _map_ack(doc: Dict[str, Any]) -> Optional[BankAckEvidence]:
    payment_id = (
        _first_str(doc, "paymentId", "payment_id", "paymentReference", "payment_reference", "koreId", "kore_id")
        or ""
    )
    bank_ref = _first_str(doc, "bankReference", "bank_reference", "ackReference", "ack_reference", "uetr", "reference")
    channel = _first_str(doc, "channel", "messageType", "message_type", "ackType", "ack_type", "source", "swift")
    if not bank_ref or not channel:
        return None

    evidence_class = _first_str(doc, "evidenceClass", "evidence_class")
    bank_issued = (
        doc.get("bankIssued") is True
        or doc.get("bank_issued") is True
        or evidence_class in _BANK_ISSUED_EVIDENCE_CLASSES
    )

    return BankAckEvidence(
        payment_id=payment_id,
        bank_reference=bank_ref,
        channel=channel,
        amount=_first_dec(doc, "amount"),
        currency=_first_str(doc, "currency", "ccy"),
        beneficiary_id=_first_str(doc, "beneficiaryId", "beneficiary_id"),
        destination_address=_first_str(doc, "destinationAddress", "destination_address", "account", "accountNumber"),
        acknowledged_at=_first_str(doc, "acknowledgedAtUtc", "acknowledged_at", "capturedAt", "captured_at"),
        evidence_hash=_first_str(doc, "evidenceHash", "evidence_hash", "signature", "messageHash", "message_hash", "rawPayloadSha256", "evidenceRef"),
        uetr=_first_str(doc, "uetr", "uetrReference", "uetr_reference", "endToEndUetr"),
        bank_issued=bank_issued,
    )


def _ambiguous_outcome(state: str, reason: Optional[str]) -> bool:
    if state in ("PENDING", "HELD", "SUSPENSE", "UNKNOWN", "REVERSED"):
        return True
    r = (reason or "").upper()
    return "DUPLICATE" in r or "INDETERMINATE" in r or "PAYMENT_IDENTITY" in r
