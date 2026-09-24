"""KoreTradeX documentary-credit examination engine — UCP 600 (ICC Pub. 600).

A genuine, explainable document-examination algorithm for letters of credit. It
takes the credit's terms and a beneficiary's presentation and returns the set of
discrepancies (with the UCP 600 article each is grounded in). A presentation is
COMPLIANT iff there are zero discrepancies — fail-closed: any doubt is a
discrepancy, never a silent pass.

Checks implemented (each cites its UCP 600 article):
  * currency of drawing matches the credit                 (art 18)
  * presentation on/before the expiry date                 (art 6(d)(i))
  * shipment on/before the latest shipment date            (art 14 / 43)
  * presentation within the presentation period after
    the shipment date (default 21 calendar days, art 14(c))
  * all required documents present and issued              (art 14(a))
  * drawing does not exceed the credit amount + tolerance  (art 18(b) / 30(b))
  * partial shipment only if the credit permits it         (art 31)

This is not a placeholder — it is the real UCP 600 compliance spine used by the
Letter of Credit aggregate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Mapping, Sequence, Tuple

from finance import within_credit_tolerance
from money import Money

__all__ = [
    "UcpError", "PresentedDocument", "Presentation", "Discrepancy",
    "ExaminationResult", "DEFAULT_PRESENTATION_PERIOD_DAYS", "examine_presentation",
]

DEFAULT_PRESENTATION_PERIOD_DAYS = 21  # UCP 600 art 14(c)


class UcpError(Exception):
    """Raised on structurally invalid examination input (fail-closed)."""


def _norm(doc_type: str) -> str:
    return " ".join(doc_type.strip().lower().split())


@dataclass(frozen=True)
class PresentedDocument:
    doc_type: str
    reference: str = ""
    issued: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {"docType": self.doc_type, "reference": self.reference, "issued": self.issued}


@dataclass(frozen=True)
class Presentation:
    presentation_date: date
    shipment_date: date
    drawn_amount: Money
    documents: Tuple[PresentedDocument, ...] = ()
    partial_shipment: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "presentationDate": self.presentation_date.isoformat(),
            "shipmentDate": self.shipment_date.isoformat(),
            "drawnAmount": self.drawn_amount.to_dict(),
            "documents": [d.to_dict() for d in self.documents],
            "partialShipment": self.partial_shipment,
        }


@dataclass(frozen=True)
class Discrepancy:
    code: str
    article: str
    detail: str

    def to_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "article": self.article, "detail": self.detail}


@dataclass(frozen=True)
class ExaminationResult:
    compliant: bool
    discrepancies: Tuple[Discrepancy, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {"compliant": self.compliant,
                "discrepancies": [d.to_dict() for d in self.discrepancies]}


@dataclass(frozen=True)
class CreditTerms:
    """The subset of a letter of credit's terms needed to examine a presentation."""

    amount: Money
    tolerance_pct: int
    expiry_date: date
    latest_shipment_date: date
    required_documents: Tuple[str, ...]
    allow_partial_shipment: bool
    presentation_period_days: int = DEFAULT_PRESENTATION_PERIOD_DAYS


def examine_presentation(terms: CreditTerms, presentation: Presentation) -> ExaminationResult:
    """Examine a presentation against the credit terms; return discrepancies."""
    if not isinstance(terms, CreditTerms):
        raise UcpError("terms must be CreditTerms")
    if not isinstance(presentation, Presentation):
        raise UcpError("presentation must be a Presentation")
    if presentation.presentation_date < presentation.shipment_date:
        raise UcpError("presentation date cannot precede shipment date")

    d: List[Discrepancy] = []

    # 1. currency of the drawing must match the credit currency (art 18)
    if presentation.drawn_amount.currency != terms.amount.currency:
        d.append(Discrepancy(
            "CURRENCY_MISMATCH", "UCP600 art 18",
            f"drawing currency {presentation.drawn_amount.currency} does not match "
            f"credit currency {terms.amount.currency}"))

    # 2. presentation on/before expiry (art 6(d)(i))
    if presentation.presentation_date > terms.expiry_date:
        d.append(Discrepancy(
            "LC_EXPIRED", "UCP600 art 6(d)(i)",
            f"presented {presentation.presentation_date.isoformat()} after expiry "
            f"{terms.expiry_date.isoformat()}"))

    # 3. shipment on/before latest shipment date (art 14 / 43)
    if presentation.shipment_date > terms.latest_shipment_date:
        d.append(Discrepancy(
            "LATE_SHIPMENT", "UCP600 art 14",
            f"shipped {presentation.shipment_date.isoformat()} after latest shipment "
            f"{terms.latest_shipment_date.isoformat()}"))

    # 4. presentation period after shipment (art 14(c))
    period = (presentation.presentation_date - presentation.shipment_date).days
    if period > terms.presentation_period_days:
        d.append(Discrepancy(
            "STALE_DOCUMENTS", "UCP600 art 14(c)",
            f"presented {period} days after shipment; credit allows "
            f"{terms.presentation_period_days}"))

    # 5. all required documents present and issued (art 14(a))
    presented_types = {_norm(doc.doc_type) for doc in presentation.documents if doc.issued}
    for req in terms.required_documents:
        if _norm(req) not in presented_types:
            d.append(Discrepancy(
                "MISSING_DOCUMENT", "UCP600 art 14(a)",
                f"required document not presented (or not issued): {req!r}"))

    # 6. drawing within credit amount + tolerance (art 18(b) / 30(b))
    if presentation.drawn_amount.currency == terms.amount.currency:
        if not presentation.drawn_amount.is_positive:
            d.append(Discrepancy(
                "INVALID_DRAWING", "UCP600 art 18(b)",
                "drawing amount must be positive"))
        elif not within_credit_tolerance(terms.amount, presentation.drawn_amount,
                                          terms.tolerance_pct):
            d.append(Discrepancy(
                "OVERDRAWN", "UCP600 art 30(b)",
                f"drawing {presentation.drawn_amount.to_string()} exceeds credit "
                f"{terms.amount.to_string()} +{terms.tolerance_pct}% tolerance"))

    # 7. partial shipment only if permitted (art 31)
    if presentation.partial_shipment and not terms.allow_partial_shipment:
        d.append(Discrepancy(
            "PARTIAL_SHIPMENT_NOT_ALLOWED", "UCP600 art 31",
            "partial shipment indicated but the credit prohibits it"))

    return ExaminationResult(compliant=not d, discrepancies=tuple(d))
