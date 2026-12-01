"""ZAR EFT route adapter (SETTLEMENT-002) — PASA EFT credit.

Prepares a pain.001-shaped credit initiation against the verified sponsoring
bank route. Field names follow the handoff's EFT route block:
sponsoringBankId / originatingBranchCode / originatingAccountToken /
beneficiaryBankId / beneficiaryBranchCode / beneficiaryAccountToken /
paymentReferenceRequired.
"""
from __future__ import annotations

from typing import Any, Dict

from ..errors import SettlementBlocked
from ..model import PaymentInstruction, PreparedSubmission, RailRoute, SettlementRoot
from .base import RailAdapter


class EftRailAdapter(RailAdapter):
    rail = "EFT"
    MESSAGE_VERSION = "pain.001.001.03"

    def required_route_attributes(self) -> Dict[str, str]:
        return {
            "sponsoringBankId": "sponsoring bank",
            "originatingBranchCode": "originating branch code",
            "originatingAccountToken": "originating account token",
            "beneficiaryBankId": "beneficiary bank",
            "beneficiaryBranchCode": "beneficiary branch code",
            "beneficiaryAccountToken": "beneficiary account token",
        }

    def prepare(self, root: SettlementRoot, route: RailRoute,
                ins: PaymentInstruction) -> PreparedSubmission:
        self.check_route_attributes(route, ins)
        a = route.attributes
        # Vault resolution happens here, at the edge, immediately before the
        # artifact is built. Resolved secrets live only in the payload that is
        # handed to the bank gateway — never in engine state or events.
        orig_account = self._resolve(a["originatingAccountToken"],
                                     "originatingAccountToken", ins)
        bene_account = self._resolve(a["beneficiaryAccountToken"],
                                     "beneficiaryAccountToken", ins)
        if a.get("paymentReferenceRequired") and not ins.payment_purpose:
            raise SettlementBlocked(
                "PAYMENT_REFERENCE_REQUIRED", "PURPOSE_MISSING",
                "EFT route requires a payment reference/purpose",
                category="VALIDATION", correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
                settlement_root_id=ins.settlement_root_id)
        payload = {
            "message_type": self.MESSAGE_VERSION,
            "payment_id": ins.payment_id,
            "correlation_id": ins.correlation_id,
            "end_to_end_id": ins.extra.get("end_to_end_id", ins.payment_id),
            "currency": ins.currency,
            "amount": ins.amount,
            "payment_purpose": ins.payment_purpose,
            "effective_date": ins.effective_date,
            "debtor": {
                "entity_id": root.originator.legal_entity_id,
                "bank_id": a["sponsoringBankId"],
                "branch_code": a["originatingBranchCode"],
                "account": orig_account,          # resolved — gateway-bound only
            },
            "creditor": {
                "entity_id": ins.beneficiary_id,
                "bank_id": a["beneficiaryBankId"],
                "branch_code": a["beneficiaryBranchCode"],
                "account": bene_account,          # resolved — gateway-bound only
            },
            "compliance_case_id": ins.compliance_case_id,
            "authorization_id": ins.authorization_id,
        }
        return PreparedSubmission(
            rail=self.rail, root_id=root.root_id, payment_id=ins.payment_id,
            payload=payload, format_version=self.MESSAGE_VERSION,
            idempotency_key=ins.idempotency_key)
