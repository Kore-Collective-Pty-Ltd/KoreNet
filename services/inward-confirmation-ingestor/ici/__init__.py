"""Inward Confirmation Ingestor (ICI).

Captures GENUINE inbound bank confirmations — SWIFT MT910 (Confirmation of
Credit) and ISO 20022 camt.054 (Bank-to-Customer Debit/Credit Notification) —
plus optional SWIFT gpi Tracker pulls, correlates them to our outward payment
by UETR, and exposes the captured account-servicer (inward) reference in the
exact shape the Payment Confirmation Reconciler (PCR) consumes via
``EVIDENCE_SOURCE_URL``.

Doctrine: capture-only. This service NEVER posts to a ledger, NEVER reconciles,
NEVER moves or confirms a payment itself. It only records what a bank actually
sent, keyed on UETR, and serves it back. Nothing is ever fabricated: with no
genuine inbound message and no configured gpi source it records and returns
nothing (fail-closed).
"""

__version__ = "1.0.0"
