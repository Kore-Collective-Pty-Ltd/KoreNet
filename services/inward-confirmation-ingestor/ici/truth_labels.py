"""Canonical payment-truth evidence-class labels for captured records.

Maps each captured confirmation / statement / system-ack onto the
``EvidenceClass`` vocabulary of ``services/shared/payment_truth.py``
(``transport_ack``, ``rail_settlement``, ``destination_posting``,
``beneficiary_credit``, ``end_to_end``) — or ``None`` when the record is
evidence of something the canonical classes do not name (a rejection, a
cancellation request, an unclassified status advice).

Doctrine (fail-closed, never upgrades):

* ``BENEFICIARY_CREDIT`` is NEVER assigned here. This service captures and
  correlates; it does not hold the registered instruction (amount/currency/
  destination) that canonical beneficiary-credit evidence must match. The
  strongest label a credit-side confirmation can truthfully carry is
  ``destination_posting`` — a posting observed at the account-servicing bank.
* ``END_TO_END`` is never assigned — it requires a verified
  beneficiary-credit fact this service cannot produce.
* Status reports (pacs.002/pain.002/camt.029, gpi pulls, MT19x advice) map to
  ``rail_settlement`` ONLY for accepted-settlement-complete family statuses
  (ACCC/ACSC/ACSP). Rejections, cancellations, receipts and pending states
  get no settlement label.
* Account statements are booking evidence on the account the bank services —
  ``destination_posting``.
* SWIFT network acks (MT012 delivery / MT019 abort) are transport evidence —
  ``transport_ack``. MT019 is a NEGATIVE ack; the class still names what the
  evidence IS (transport-level), not a payment outcome.

Pure functions over the raw ``AckSource`` *value* strings — no imports from
the rest of ``ici`` (same constraint as ``provenance.py``), so ``models``
can use it without an import cycle.
"""

from __future__ import annotations

from typing import Optional

# Values mirror payment_truth.EvidenceClass exactly; kept as literals so this
# module stays dependency-free (the canonical enum is the source of truth —
# these strings must match ``EvidenceClass.value``).
CLASS_TRANSPORT_ACK = "transport_ack"
CLASS_RAIL_SETTLEMENT = "rail_settlement"
CLASS_DESTINATION_POSTING = "destination_posting"
CLASS_BENEFICIARY_CREDIT = "beneficiary_credit"
CLASS_END_TO_END = "end_to_end"

# ISO 20022 / gpi statuses that mean "accepted, settlement completed" on the
# rail — rail-settlement evidence, still NOT destination-posting or credit.
_SETTLED_STATUSES = frozenset({"ACCC", "ACSC", "ACSP"})

# Sources whose capture is a booking on an account the bank services.
_STATEMENT_SOURCES = frozenset(
    {"MT940", "MT942", "MT950", "camt.052", "camt.053", "bank.api"}
)


def _norm(value: object) -> str:
    return str(getattr(value, "value", value) or "").strip()


def _status_head(ack_status: Optional[str]) -> str:
    """First status token of an ack_status (e.g. 'ACSC/IBAN' -> 'ACSC')."""
    return (_norm(ack_status).split("/", 1)[0].strip().upper())


def confirmation_evidence_class(source: object, ack_status: Optional[str]) -> Optional[str]:
    """Evidence class for a UETR-correlated InwardConfirmation, or None."""
    src = _norm(source)
    status = _status_head(ack_status)

    if src == "MT910":
        # SWIFT Confirmation of Credit from the account servicer — a credit
        # posted on the serviced account. Posting-class evidence; never
        # beneficiary_credit (no instruction match is held here).
        return CLASS_DESTINATION_POSTING
    if src == "MT900":
        # Confirmation of Debit — the debit leg executed on the rail.
        return CLASS_RAIL_SETTLEMENT
    if src == "camt.054":
        # Debit/Credit Notification — a posting notification. DBIT-prefixed
        # statuses are debit-side (rail); credit-side is a destination posting.
        if status.startswith("DBIT"):
            return CLASS_RAIL_SETTLEMENT
        return CLASS_DESTINATION_POSTING
    if src in ("pacs.002", "pain.002", "camt.029"):
        return CLASS_RAIL_SETTLEMENT if status in _SETTLED_STATUSES else None
    if src in ("MT199", "MT299", "gpi"):
        # Free-format advice / tracker pull: only a stated settled-family
        # status is rail-settlement evidence; anything else is not.
        return CLASS_RAIL_SETTLEMENT if status in _SETTLED_STATUSES else None
    if src == "camt.056":
        # Cancellation request — explicitly never settlement evidence.
        return None
    return None


def statement_evidence_class(source: object, entries: object = None) -> Optional[str]:
    """Evidence class for an InwardStatement (booked lines on an account).

    A bank-api wrapper carrying an instruction echo is not posting evidence at
    all, even though it is stored in the statement-evidence table for lack of a
    separate instruction-evidence table. Fail closed by omitting the canonical
    posting label whenever any entry is explicitly typed as an echo.
    """
    if _norm(source) not in _STATEMENT_SOURCES:
        return None
    try:
        entry_items = list(entries or ())
    except TypeError:
        entry_items = []
    if any(
        str(getattr(entry, "transaction_type", "") or "").strip().upper()
        == "INSTRUCTION_ECHO"
        for entry in entry_items
    ):
        return None
    return CLASS_DESTINATION_POSTING


def system_ack_evidence_class(source: object) -> Optional[str]:
    """Evidence class for a SWIFT network system message (MT012/MT019)."""
    return CLASS_TRANSPORT_ACK if _norm(source) in ("MT012", "MT019") else None
