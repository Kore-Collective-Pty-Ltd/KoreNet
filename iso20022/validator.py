from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List
import re

from iso20022.parser import extract_payment_summary, parse_xml_message

BIC_RE = re.compile(r"^[A-Z0-9]{8}([A-Z0-9]{3})?$")
UETR_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


@dataclass
class ISOValidationReport:
    valid: bool
    errors: List[str]
    warnings: List[str]
    summary: Dict[str, str]


class ISO20022Validator:
    def validate_xml(self, xml_text: str) -> ISOValidationReport:
        doc = parse_xml_message(xml_text)
        return self.validate_document(doc)

    def validate_document(self, document: Dict[str, object]) -> ISOValidationReport:
        summary = extract_payment_summary(document)  # type: ignore[arg-type]
        errors: List[str] = []
        warnings: List[str] = []

        message_id = str(summary.get("messageId", "")).strip()
        if not message_id:
            errors.append("Missing Group Header messageId")

        num_txs = str(summary.get("numberOfTransactions", "")).strip()
        if num_txs and num_txs != "1":
            warnings.append("Expected single transaction message in this flow")

        amount_text = str(summary.get("interbankSettlementAmount", "")).strip()
        try:
            amount = float(amount_text)
            if amount <= 0:
                errors.append("Settlement amount must be positive")
        except ValueError:
            errors.append("Invalid interbank settlement amount")

        currency = str(summary.get("currency", "")).strip().upper()
        if len(currency) != 3:
            errors.append("Currency must be ISO4217 alpha-3")

        uetr = str(summary.get("uetr", "")).strip()
        if uetr and not UETR_RE.match(uetr):
            errors.append("Invalid UETR format")
        if not uetr:
            warnings.append("Missing UETR; gpi traceability will be reduced")

        return ISOValidationReport(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            summary={k: str(v) for k, v in summary.items()},
        )


def validate_bic(bic: str) -> bool:
    return BIC_RE.match((bic or "").strip().upper()) is not None
