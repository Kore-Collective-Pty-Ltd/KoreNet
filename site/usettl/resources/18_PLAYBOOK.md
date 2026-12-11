# the Member Bank — Operations Playbook

## Scenario: desk pod restarts repeatedly
Check logs for `forward failed`/connection reset → upstream channel or
Service Bus issue, not app crash. Stabilize upstream; desk recovers itself.

## Scenario: crossing stuck OPEN
`crossing_status` → if counterparty desk down, hold; if bank-side pending,
state stays PENDING_BANK_CHANNEL — do not force SETTLED.

## Scenario: manifest expiry approaching
Rotate via credential runbook — new pairing cert, re-sign, re-admit before
expiresAt. Lapsed manifest = desk suspended until re-admitted.

## Scenario: member misses release deadline
Notice issued → suspension at deadline → revocation + router removal +
unacknowledged-funds sweep to SANTACO per letter terms.

## Scenario: new corridor request
Draft manifest amendment (scopes) → both parties sign → re-admit →
test crossing on the new rail.
