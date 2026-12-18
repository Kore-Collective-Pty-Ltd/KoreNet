"""Canonical payment-truth evidence-class labels for PCR outcomes.

Maps the evidence PCR actually holds onto the ``EvidenceClass`` vocabulary of
``services/shared/payment_truth.py`` (``transport_ack``, ``rail_settlement``,
``destination_posting``, ``beneficiary_credit``, ``end_to_end``) — or ``None``
when the record is not evidence of a named class.

Doctrine (fail-closed, never upgrades):

* ``BENEFICIARY_CREDIT`` and ``END_TO_END`` are NEVER assigned here. PCR
  reconciles confirmations; it does not hold the registered instruction
  (amount/currency/destination) that canonical beneficiary-credit evidence
  must match, and its evidence is not counterparty-authenticated to that
  standard.
* An upstream ``evidenceClass`` label (e.g. emitted by the ICI
  ``evidence_dict``) is propagated ONLY when it is a canonical class value —
  an unrecognised or stronger-than-justified label is dropped, never trusted.
* ``pg.settlement_transactions`` evidence (external settlement_reference +
  bank SWIFT recorded by the settlement store) is ``rail_settlement`` — a
  rail-level settlement record. It is NOT destination posting and NEVER
  beneficiary credit.
* ``gbcc.captured_ack`` / unlabelled captures carry no class — an ACK
  reference alone is not settlement evidence.

Values are literals pinned to ``EvidenceClass.value`` so this module stays
dependency-free (same constraint as ``ici/truth_labels.py``).
"""

from __future__ import annotations

from typing import Optional

CLASS_TRANSPORT_ACK = "transport_ack"
CLASS_RAIL_SETTLEMENT = "rail_settlement"
CLASS_DESTINATION_POSTING = "destination_posting"
CLASS_BENEFICIARY_CREDIT = "beneficiary_credit"
CLASS_END_TO_END = "end_to_end"

CANONICAL_CLASSES = frozenset(
    {
        CLASS_TRANSPORT_ACK,
        CLASS_RAIL_SETTLEMENT,
        CLASS_DESTINATION_POSTING,
        CLASS_BENEFICIARY_CREDIT,
        CLASS_END_TO_END,
    }
)

# Classes PCR is permitted to surface. beneficiary_credit / end_to_end are
# excluded by construction — see module docstring.
_ALLOWED_CLASSES = frozenset(
    {CLASS_TRANSPORT_ACK, CLASS_RAIL_SETTLEMENT, CLASS_DESTINATION_POSTING}
)

# Evidence sources PCR can produce itself (DefaultSources / PgSources).
_SOURCE_CLASSES = {
    # ICI bank-api statement captures are account-booking evidence.
    "bank.api": CLASS_DESTINATION_POSTING,
    # Settlement-store rows: external settlement_reference + bank SWIFT.
    "pg.settlement_transactions": CLASS_RAIL_SETTLEMENT,
}


def _norm(value: object) -> str:
    return str(getattr(value, "value", value) or "").strip()


def canonical_evidence_class(
    source: object,
    upstream_class: Optional[object] = None,
) -> Optional[str]:
    """Return the canonical evidence class for one ConfirmationEvidence.

    ``upstream_class`` is the ``evidenceClass`` field carried by an upstream
    evidence body (ICI ``evidence_dict``). It wins when canonical and within
    PCR's permitted set; otherwise the source-derived mapping applies; else
    None — never a guessed upgrade.
    """
    up = _norm(upstream_class)
    if up in _ALLOWED_CLASSES:
        return up
    src = _norm(source)
    return _SOURCE_CLASSES.get(src)
