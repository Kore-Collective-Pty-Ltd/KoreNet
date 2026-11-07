"""ZAR RTGS route adapter (SETTLEMENT-002) — SAMOS high-value settlement.

Prepares a pacs.008-shaped FI-to-FI credit transfer between the verified
sending and receiving institutions (BIC-identified, per the handoff's RTGS
route block).
"""
from __future__ import annotations

from typing import Any, Dict

from ..model import PaymentInstruction, PreparedSubmission, RailRoute, SettlementRoot
from .base import RailAdapter


class RtgsRailAdapter(RailAdapter):
    rail = "RTGS"
    MESSAGE_VERSION = "pacs.008.001.08"

    def required_route_attributes(self) -> Dict[str, str]:
        return {
            "sendingInstitutionId": "sending institution",
            "sendingInstitutionBic": "sending institution BIC",
            "receivingInstitutionId": "receiving institution",
            "receivingInstitutionBic": "receiving institution BIC",
            "originatingAccountToken": "originating account token",
            "beneficiaryAccountToken": "beneficiary account token",
        }

    def prepare(self, root: SettlementRoot, route: RailRoute,
                ins: PaymentInstruction) -> PreparedSubmission:
        self.check_route_attributes(route, ins)
        a = route.attributes
        orig_account = self._resolve(a["originatingAccountToken"],
                                     "originatingAccountToken", ins)
        bene_account = self._resolve(a["beneficiaryAccountToken"],
                                     "beneficiaryAccountToken", ins)
        payload = {
            "message_type": self.MESSAGE_VERSION,
            "settlement_method": "CLRG",          # SAMOS RTGS clearing settlement
            "payment_id": ins.payment_id,
            "correlation_id": ins.correlation_id,
            "end_to_end_id": ins.extra.get("end_to_end_id", ins.payment_id),
            "uetr": ins.extra.get("uetr", ""),
            "currency": ins.currency,
            "amount": ins.amount,
            "payment_purpose": ins.payment_purpose,
            "value_date": ins.effective_date,
            "sending_institution": {
                "id": a["sendingInstitutionId"],
                "bic": a["sendingInstitutionBic"],
            },
            "receiving_institution": {
                "id": a["receivingInstitutionId"],
                "bic": a["receivingInstitutionBic"],
            },
            "debtor_account": orig_account,        # resolved — gateway-bound only
            "creditor_account": bene_account,      # resolved — gateway-bound only
            "compliance_case_id": ins.compliance_case_id,
            "authorization_id": ins.authorization_id,
        }
        return PreparedSubmission(
            rail=self.rail, root_id=root.root_id, payment_id=ins.payment_id,
            payload=payload, format_version=self.MESSAGE_VERSION,
            idempotency_key=ins.idempotency_key)
