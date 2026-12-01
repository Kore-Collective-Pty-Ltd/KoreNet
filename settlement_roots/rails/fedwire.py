"""USD Fedwire route adapter (SETTLEMENT-003) — Fedwire Funds transfer.

Prepares a Fedwire-shaped {3600}-style funds transfer between verified
sending and receiving institutions, with routing tokens resolved via vault.
"""
from __future__ import annotations

from typing import Any, Dict

from ..model import PaymentInstruction, PreparedSubmission, RailRoute, SettlementRoot
from .base import RailAdapter


class FedwireRailAdapter(RailAdapter):
    rail = "FEDWIRE"
    MESSAGE_VERSION = "FEDWIRE-FUNDS-3600"

    def required_route_attributes(self) -> Dict[str, str]:
        return {
            "sendingInstitutionId": "sending institution",
            "receivingInstitutionId": "receiving institution",
            "sendingRoutingToken": "sending routing token",
            "receivingRoutingToken": "receiving routing token",
        }

    def prepare(self, root: SettlementRoot, route: RailRoute,
                ins: PaymentInstruction) -> PreparedSubmission:
        self.check_route_attributes(route, ins)
        a = route.attributes
        sending_rt = self._resolve(a["sendingRoutingToken"], "sendingRoutingToken", ins)
        receiving_rt = self._resolve(a["receivingRoutingToken"], "receivingRoutingToken", ins)
        orig_account = self._resolve(
            ins.originator_account_token or root.originator.account_token,
            "originatorAccountToken", ins)
        bene_account = self._resolve(
            ins.beneficiary_account_token or root.beneficiary.account_token,
            "beneficiaryAccountToken", ins)
        payload = {
            "message_type": self.MESSAGE_VERSION,
            "payment_id": ins.payment_id,
            "correlation_id": ins.correlation_id,
            "imad_seed": ins.extra.get("imad_seed", ""),
            "currency": ins.currency,
            "amount": ins.amount,
            "payment_purpose": ins.payment_purpose,
            "value_date": ins.effective_date,
            "sender": {
                "institution_id": a["sendingInstitutionId"],
                "routing": sending_rt,             # resolved — gateway-bound only
                "account": orig_account,           # resolved — gateway-bound only
            },
            "receiver": {
                "institution_id": a["receivingInstitutionId"],
                "routing": receiving_rt,           # resolved — gateway-bound only
                "account": bene_account,           # resolved — gateway-bound only
                "name": root.beneficiary.legal_name,
            },
            "compliance_case_id": ins.compliance_case_id,
            "authorization_id": ins.authorization_id,
        }
        return PreparedSubmission(
            rail=self.rail, root_id=root.root_id, payment_id=ins.payment_id,
            payload=payload, format_version=self.MESSAGE_VERSION,
            idempotency_key=ins.idempotency_key)
