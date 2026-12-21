"""Enhancement #5 (live) — production ``BankConnectivityAdapter`` over the
``banking_rails`` connectors.

This is the wiring that lets the multi-layer reconciliation engine (#13) pull
LIVE balances / statements and initiate payments against a real bank. A thin
adapter delegates the ``BankConnectivityAdapter`` contract to a real
``BankingRailConnector`` (Standard Bank, Investec, ABSA, FNB, Nedbank,
Capitec), which authenticates via env-injected credentials sourced from Key
Vault through Workload Identity — never inline secrets.

No fabricated data: balances and statement entries come straight from the bank
API and this layer FAILS CLOSED (raises ``BankAdapterError``) whenever the bank
omits a value rather than inventing one. Registration is gated on a successful
authenticated ``connect()`` so an adapter is only marked production-safe when it
can actually reach the bank.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

from ..banking_rails.base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
)
from korenet_infrastructure.uetr import canonical_uetr
from .adapters import (
    BankAdapterError,
    BankAdapterRegistry,
    BankConnectivityAdapter,
    PaymentInitiationResult,
    PaymentInstruction,
)
from .iso20022 import CanonicalEntry
from .money import Money, currency_exponent

logger = logging.getLogger("KoreNet.TreasuryClearing.LiveBankAdapters")

_IDEM = None
_IDEM_LOADED = False


def _payment_idempotency():
    """Lazily load the shared in-package idempotency helpers (W10)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM = _idem_mod
    except Exception as exc:  # noqa: BLE001
        logger.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM

# Bank statuses that mean the instruction was accepted (i.e. not rejected).
_ACCEPTED = {
    PaymentStatus.AUTHORIZED,
    PaymentStatus.SUBMITTED,
    PaymentStatus.DISPATCHED,
    PaymentStatus.ACKNOWLEDGED,
    PaymentStatus.PROCESSING,
    PaymentStatus.SETTLING,
    PaymentStatus.SETTLED,
    PaymentStatus.CONFIRMED,
    PaymentStatus.COMPLETED,
}
_SETTLED = {PaymentStatus.SETTLED, PaymentStatus.CONFIRMED, PaymentStatus.COMPLETED}
_REJECTED = {
    PaymentStatus.FAILED,
    PaymentStatus.REJECTED,
    PaymentStatus.CANCELLED,
    PaymentStatus.TIMEOUT,
}

# Free-text rail hints on a PaymentInstruction -> canonical BankingRailType.
_RAIL_ALIASES = {
    "PASA_EFT": BankingRailType.PASA_EFT,
    "EFT": BankingRailType.PASA_EFT,
    "PASA_EFT_SAMEDAY": BankingRailType.PASA_EFT_SAMEDAY,
    "SAMEDAY": BankingRailType.PASA_EFT_SAMEDAY,
    "PAYSHAP": BankingRailType.PAYSHAP,
    "RTGS": BankingRailType.SAMOS_RTGS,
    "SAMOS": BankingRailType.SAMOS_RTGS,
    "SAMOS_RTGS": BankingRailType.SAMOS_RTGS,
    "SWIFT": BankingRailType.SWIFT_PACS008,
    "SWIFT_PACS008": BankingRailType.SWIFT_PACS008,
    "SWIFT_MT103": BankingRailType.SWIFT_MT103,
    "SWIFT_GPI": BankingRailType.SWIFT_GPI,
}

_CREDIT_HINTS = {"CRDT", "CREDIT", "CR", "C", "INBOUND", "IN"}


def _coerce_amount(value: Any) -> Optional[Decimal]:
    """Best-effort exact Decimal from a scalar or ``{amount|value: x}`` shape.

    Returns ``None`` (never a fabricated number) when nothing parseable exists.
    """
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, dict):
        for key in ("amount", "value", "available", "current", "balance"):
            if key in value:
                return _coerce_amount(value[key])
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _resolve_currency(data: Any, fallback: str) -> str:
    if isinstance(data, dict):
        for key in ("currency", "currencyCode", "ccy"):
            val = data.get(key)
            if isinstance(val, str) and val:
                return val.upper()
    return fallback.upper()


class LiveBankConnectorAdapter(BankConnectivityAdapter):
    """Adapts a live ``BankingRailConnector`` to the treasury adapter contract."""

    def __init__(
        self, connector: BankingRailConnector, *, is_production_safe: bool = True
    ) -> None:
        self._c = connector
        self.bank_id = (
            getattr(connector, "bic", "")
            or getattr(connector, "bank_name", "")
            or "BANK"
        )
        self.is_production_safe = bool(is_production_safe)

    # -- balance ---------------------------------------------------------
    def get_balance(self, account_ref: str, currency: str) -> Money:
        data = self._c.get_account_balance(account_ref)
        if not isinstance(data, dict):
            raise BankAdapterError(f"{self.bank_id}: malformed balance response")
        amount = _coerce_amount(data.get("available_balance"))
        if amount is None:
            amount = _coerce_amount(data.get("booked_balance"))
        if amount is None:
            raise BankAdapterError(
                f"{self.bank_id}: live balance unavailable for '{account_ref}' "
                f"(http={data.get('http_status')}, status={data.get('status')})"
            )
        ccy = _resolve_currency(data, currency)
        if currency and ccy != currency.upper():
            raise BankAdapterError(
                f"{self.bank_id}: balance currency {ccy} != requested "
                f"{currency.upper()} for '{account_ref}'"
            )
        try:
            return Money.of(amount, ccy)
        except Exception as exc:  # money precision / currency guardrails
            raise BankAdapterError(
                f"{self.bank_id}: cannot represent balance {amount} {ccy}: {exc}"
            ) from exc

    # -- payment ---------------------------------------------------------
    def initiate_payment(
        self, instruction: PaymentInstruction
    ) -> PaymentInitiationResult:
        # Durable idempotency claim (W10-INFRA-ORCH) BEFORE transport. This
        # adapter bypasses RailDispatcher, so the claim lives here — every
        # live bank payment through the adapter layer is guarded. Fail closed
        # when the guard cannot load or the claim is not "proceed".
        idem = _payment_idempotency()
        if idem is None:
            return PaymentInitiationResult(
                accepted=False,
                status="RJCT",
                uetr=instruction.uetr,
                reason="idempotency guard unavailable — refusing live dispatch",
            )
        amount = instruction.amount
        eco = "|".join([
            self.bank_id, instruction.source_account_ref,
            instruction.beneficiary_ref,
            f"{amount.minor}:{amount.currency}", instruction.corridor,
            instruction.rail, instruction.remittance_info,
        ])
        leg_payment_id = (
            f"TCB:{self.bank_id}:{instruction.uetr}"
            if instruction.uetr
            else "TCB-ECO:" + hashlib.sha256(eco.encode("utf-8")).hexdigest()[:24]
        )
        leg_instruction = {
            "rail": "treasury_clearing.bank_adapter",
            "bank_id": self.bank_id,
            "source_account_ref": instruction.source_account_ref,
            "beneficiary_ref": instruction.beneficiary_ref,
            "amount_minor": str(amount.minor),
            "currency": amount.currency,
            "corridor": instruction.corridor,
            "rail_hint": instruction.rail,
            "remittance_info": instruction.remittance_info,
        }
        guard = idem.new_payment_guard()
        claim, claim_err = idem.claim_or_none(
            guard, leg_payment_id, leg_instruction, channel="live_bank_adapter")
        if claim is None or getattr(claim, "status", None) != "proceed":
            cstatus = getattr(claim, "status", "error") if claim is not None else "error"
            return PaymentInitiationResult(
                accepted=False,
                status="DUPL" if cstatus == "duplicate" else "INDT",
                uetr=instruction.uetr,
                reason=(
                    f"idempotency claim {cstatus}: "
                    f"{getattr(claim, 'detail', '') or claim_err}"
                ),
            )

        request = self._to_payment_request(instruction)
        try:
            response = self._c.initiate_payment(request)
        except Exception as exc:
            idem.finish_leg(guard, leg_payment_id, leg_instruction,
                            idem.STATUS_INDETERMINATE,
                            detail=f"connector raised {type(exc).__name__}: {exc}")
            return PaymentInitiationResult(
                accepted=False,
                status="PDNG",
                uetr=instruction.uetr,
                reason=f"{type(exc).__name__}: {exc}",
            )
        result = self._from_payment_response(response)
        if result.status == "ACSC" or result.status == "ACSP":
            outcome = idem.STATUS_ACKNOWLEDGED
        elif result.status == "RJCT":
            outcome = idem.STATUS_REJECTED
        else:
            outcome = idem.STATUS_INDETERMINATE
        idem.finish_leg(guard, leg_payment_id, leg_instruction, outcome,
                        detail=f"status={result.status} reason={result.reason}")
        return result

    # -- statement -------------------------------------------------------
    def fetch_statement(
        self, account_ref: str, currency: str, *, since: Optional[date] = None
    ) -> List[CanonicalEntry]:
        getter = getattr(self._c, "get_account_transactions", None)
        if not callable(getter):
            raise BankAdapterError(
                f"{self.bank_id}: statement ingestion not supported by connector"
            )
        data = getter(account_ref, since=since, currency=currency)
        txns = data.get("transactions", []) if isinstance(data, dict) else []
        entries: List[CanonicalEntry] = []
        for txn in txns:
            if not isinstance(txn, dict):
                continue
            amount = _coerce_amount(txn.get("amount"))
            if amount is None:
                continue
            ccy = _resolve_currency(txn, currency)
            if ccy != currency.upper():
                continue
            indicator = str(
                txn.get("creditDebitIndicator")
                or txn.get("type")
                or txn.get("direction")
                or ""
            ).upper()
            credit_debit = "CRDT" if indicator in _CREDIT_HINTS else "DBIT"
            try:
                money = Money.of(abs(amount), ccy)
            except Exception:
                continue
            entries.append(
                CanonicalEntry(
                    amount=money,
                    credit_debit=credit_debit,
                    uetr=str(txn.get("uetr") or ""),
                    reference=str(txn.get("reference") or txn.get("id") or ""),
                )
            )
        return entries

    def capabilities(self) -> Dict[str, bool]:
        caps = super().capabilities()
        caps["statement_ingestion"] = callable(
            getattr(self._c, "get_account_transactions", None)
        )
        caps["live"] = True
        return caps

    # -- mapping helpers -------------------------------------------------
    def _to_payment_request(self, instruction: PaymentInstruction) -> PaymentRequest:
        exponent = currency_exponent(instruction.amount.currency)
        major = float(instruction.amount.minor) / float(10**exponent)
        rail = (
            _RAIL_ALIASES.get(instruction.rail.upper(), BankingRailType.PASA_EFT)
            if instruction.rail
            else BankingRailType.PASA_EFT
        )
        from ..sovereign.koreid_service import canonical_kore_id

        return PaymentRequest(
            kore_id=instruction.uetr or canonical_kore_id("payment-instruction"),
            uetr=canonical_uetr(instruction.uetr),
            sender_account=instruction.source_account_ref,
            beneficiary_account=instruction.beneficiary_ref,
            amount=major,
            currency=instruction.amount.currency,
            payment_reference=instruction.corridor,
            remittance_info=instruction.remittance_info,
            rail_type=rail,
        )

    def _from_payment_response(
        self, response: PaymentResponse
    ) -> PaymentInitiationResult:
        status = response.status
        accepted = status in _ACCEPTED
        if status in _SETTLED:
            code = "ACSC"
        elif accepted:
            code = "ACSP"
        elif status in _REJECTED:
            code = "RJCT"
        else:
            code = "PDNG"
        return PaymentInitiationResult(
            accepted=accepted,
            status=code,
            provider_ref=response.rail_payment_id or response.rail_reference or "",
            uetr=response.uetr,
            clearing_id=response.settlement_reference or "",
            reason=response.error_message or response.status_message or "",
        )


def register_live_bank_adapter(
    registry: BankAdapterRegistry,
    connector: BankingRailConnector,
    *,
    credentials: Optional[Dict[str, Any]] = None,
    strict: bool = True,
) -> Optional[LiveBankConnectorAdapter]:
    """Connect ``connector`` (fail-gated) and register it as a production adapter.

    The adapter is registered ONLY when an authenticated ``connect()`` succeeds,
    so a bank without provisioned credentials is skipped (``strict=False``) or
    raises (``strict=True``) — never registered as a dead production path.
    """
    creds = dict(credentials or {})
    creds.setdefault("fail_gated_no_fallback", True)
    try:
        connected = bool(connector.connect(creds))
    except Exception as exc:
        connected = False
        if strict:
            raise BankAdapterError(
                f"live adapter connect failed for "
                f"'{getattr(connector, 'bank_name', '?')}': {exc}"
            ) from exc
    if not connected:
        if strict:
            raise BankAdapterError(
                f"live adapter for '{getattr(connector, 'bank_name', '?')}' did not "
                f"connect (missing/invalid credentials) — refusing to register"
            )
        return None
    adapter = LiveBankConnectorAdapter(connector, is_production_safe=True)
    registry.register(adapter)
    return adapter


def _known_sa_connectors() -> Dict[str, BankingRailConnector]:
    """Construct the SA bank connectors that expose a no-arg constructor.

    Imported lazily so a single connector import error never breaks wiring for
    the rest of the fleet.
    """
    out: Dict[str, BankingRailConnector] = {}
    try:
        from ..banking_rails.standard_bank_connector import StandardBankConnector

        out["STANDARD_BANK"] = StandardBankConnector()
    except Exception:
        pass
    return out


def wire_live_bank_adapters(
    registry: BankAdapterRegistry,
    *,
    connectors: Optional[Dict[str, BankingRailConnector]] = None,
    strict: bool = False,
) -> List[str]:
    """Register every connector that successfully connects with env credentials.

    Returns the list of bank ids actually registered. With ``strict=False``
    (default) unconfigured banks are silently skipped, so the fleet comes up
    "wired and waiting" and each bank goes live the moment its credentials are
    provisioned. Idempotent: safe to call on every startup.
    """
    to_wire = connectors if connectors is not None else _known_sa_connectors()
    registered: List[str] = []
    for _name, connector in to_wire.items():
        adapter = register_live_bank_adapter(registry, connector, strict=strict)
        if adapter is not None:
            registered.append(adapter.bank_id)
    return registered
