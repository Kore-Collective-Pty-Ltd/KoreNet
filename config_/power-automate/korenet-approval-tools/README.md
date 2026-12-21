# KoreNet Approval Tools Power Automate Contract

Status: PROPOSE-ONLY - LIVE CREATION BLOCKED

These artifacts define the portable connection references and JSON contracts for
three Power Automate cloud flows in the `KoreNet Docs` environment:

- `KoreNetSingleTeamsApproval`
- `KoreNetBoardQuorumApproval`
- `KoreNetSovereignSignature`

## Verified Connections

The following human-authenticated connections were verified `Connected` on
2026-08-02:

| Connector | Connection display name |
|---|---|
| Standard Approvals | KoreNet |
| Microsoft Teams | KoreNet |
| SharePoint | KoreNet Docs |

Connection resource IDs are intentionally not embedded. The solution must bind
its three connection references during governed import.

## Blocking Defect

The current FastAPI operations wait synchronously for human decisions with
30-second and 120-second HTTP timeouts. Human approvals routinely exceed those
limits. Creating flows against that contract would turn a normal pending
approval into a false infrastructure failure.

Before live flow creation, the backend must implement this asynchronous model:

1. Validate the request and fixed recipient/roster.
2. Persist a correlation-bound pending approval record.
3. Invoke the flow and return `202 Accepted` with an immutable request ID.
4. Let Power Automate collect the human decision without holding the API request.
5. Post the final result to an authenticated callback endpoint.
6. Verify callback signature, correlation, recipient identity, document hash,
   nonce, replay state, and expiry.
7. Persist the normalized `approvalEnvelope` idempotently.
8. Expose a read-only status operation for agents.

The durable store must distinguish `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`,
and `FAILED`. Duplicate callbacks must return the existing result without
creating a second envelope. Conflicting callbacks must fail closed and publish a
structured error event.

## Board Quorum

The board flow may collect responses in parallel, but it must return each raw
response with the exact Entra object ID. The flow must not assert authoritative
quorum. FastAPI independently validates unique eligible identities and computes
three approvals from the fixed seven-person roster.

## Sovereign Signature

Only Bryan Maiden (`b4847d85-c1dd-47b0-8dd3-926d0b1b2038`) may receive a
sovereign signature request. The final callback must bind the signer, document
SHA-256, and signature type (`HMAC` or `ES`). A Teams approval is evidence of a
human decision; it does not itself create an HMAC or electronic signature. The
actual signature reference and audit certificate must come from the separately
governed signing service.

## Security Boundary

These flows may request and record decisions only. They may not move money,
create bank instructions, mutate settlement or ledger state, arm PNR, mint an
RS256 runbook approval envelope, or execute a runbook. Callback URLs and trigger
URLs are secrets and must be stored only in Key Vault.
