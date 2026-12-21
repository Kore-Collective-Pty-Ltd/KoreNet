"""Payment Confirmation Reconciler (PCR).

Shadow-safe, fail-closed service that guarantees every dispatched payment either
obtains a REAL bank confirmation (outbound pre-advice transmitted + inbound ACK
captured) or is held UNCONFIRMED and escalated. It never fabricates a bank
reference, never moves money, and never arms anything.

Two directions:
  * Outbound reconciliation loop — sweeps payments in PENDING_BANK_ACK / dispatched
    but unconfirmed, (re)transmits the confirmation via the configured SWIFT gateway
    (fail-closed), and captures the inbound bank ACK.
  * Inbound confirmation-request channel — an authenticated webhook and a Service Bus
    consumer that let banks request the confirmation status for a UETR. Responds with
    real captured evidence only; unknown/unconfirmed payments return an honest
    UNCONFIRMED status and are queued for reconciliation.
"""

__version__ = "1.0.0"
