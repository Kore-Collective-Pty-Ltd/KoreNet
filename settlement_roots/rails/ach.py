"""USD ACH route adapter (SETTLEMENT-003) — NACHA ACH credit.

Prepares a NACHA-shaped ACH entry against the verified ODFI route:
odfiId / rdfiId / achCompanyIdToken / secCode (per the handoff's ACH route
block). The ACH company id and routing numbers resolve from vault tokens.
"""
from __future__ import annotations

from typing import Any, Dict

from ..errors import SettlementBlocked
from ..model import PaymentInstruction, PreparedSubmission, RailRoute, SettlementRoot
from .base import RailAdapter

_ALLOWED_SEC = {"PPD", "CCD", "CTX", "WEB", "TEL"}


class AchRailAdapter(RailAdapter):
    rail = "ACH"
    MESSAGE_VERSION = "NACHA-ACH-2026"

    def required_route_attributes(self) -> Dict[str, str]:
        return {
            "odfiId": "ODFI",
            "rdfiId": "RDFI",
            "achCompanyIdToken": "ACH company id token",
            "secCode": "SEC code",
        }

    def prepare(self, root: SettlementRoot, route: RailRoute,
                ins: PaymentInstruction) -> PreparedSubmission:
        self.check_route_attributes(route, ins)
        a = route.attributes
        sec = str(a.get("secCode", "")).upper()
        if sec not in _ALLOWED_SEC:
            raise SettlementBlocked(
                "ROUTE_ATTRIBUTES_MISSING", "SEC_CODE_INVALID",
                f"SEC code {sec!r} not permitted for this root",
                category="VALIDATION", correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
                settlement_root_id=ins.settlement_root_id)
        company_id = self._resolve(a["achCompanyIdToken"], "achCompanyIdToken", ins)
        orig_account = self._resolve(
            ins.originator_account_token or root.originator.account_token,
            "originatorAccountToken", ins)
        bene_account = self._resolve(
            ins.beneficiary_account_token or root.beneficiary.account_token,
            "beneficiaryAccountToken", ins)
        receiving_routing = self._resolve(
            root.beneficiary.routing_number_token or
            a.get("receivingRoutingToken", ""),
            "routingNumberToken", ins)
        payload = {
            "message_type": self.MESSAGE_VERSION,
            "sec_code": sec,
            "payment_id": ins.payment_id,
            "correlation_id": ins.correlation_id,
            "trace_seed": ins.extra.get("trace_seed", ins.payment_id),
            "currency": ins.currency,
            "amount": ins.amount,
            "payment_purpose": ins.payment_purpose,
            "effective_date": ins.effective_date,
            "company_id": company_id,              # resolved — gateway-bound only
            "odfi_id": a["odfiId"],
            "rdfi_id": a["rdfiId"],
            "originating_account": orig_account,   # resolved — gateway-bound only
            "receiving_account": bene_account,     # resolved — gateway-bound only
            "receiving_routing": receiving_routing,  # resolved — gateway-bound only
            "receiving_name": root.beneficiary.legal_name,
            "compliance_case_id": ins.compliance_case_id,
            "authorization_id": ins.authorization_id,
        }
        return PreparedSubmission(
            rail=self.rail, root_id=root.root_id, payment_id=ins.payment_id,
            payload=payload, format_version=self.MESSAGE_VERSION,
            idempotency_key=ins.idempotency_key)
