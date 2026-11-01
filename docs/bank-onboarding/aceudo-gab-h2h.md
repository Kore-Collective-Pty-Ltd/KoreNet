# ACEUDO trading as Global Africa Bank (GAB) - GFS API v1 host-to-host

Client: `korenet_infrastructure/banking_rails/aceudo_gab_h2h.py`
Runbook: `config/runbooks/RB-ACEUDO-GAB-H2H-TEST-001.yaml`
Key generation: `Scripts/ops/aceudo_gab_h2h_keygen.py`
Tests: `tests/test_aceudo_gab_h2h.py`

## Connection sheet (as supplied by GAB)

| Item | Value |
|---|---|
| Endpoint | `https://h2h.aceudo.co.za` |
| Port / protocol | 443, HTTPS / TLS |
| Transport | HTTPS via Cloudflare Tunnel |
| Integration type | HOST_TO_HOST |
| API | GFS API v1 |
| Authentication | Sender-specific institutional credentials + signed requests |
| Retired | `102.209.13.81` - no longer the connection destination; do not connect by IP |

Cloudflare manages the public gateway IPs and they may change, so egress
allowlists must be hostname/FQDN based (or Cloudflare's published ranges), not
a pinned IP. The client rejects IP-literal base URLs.

| Operation | Method and path | Client method |
|---|---|---|
| Submit GFS instruction | `POST /api/v1/fiat/instructions` | `submit_instruction` |
| Instruction status | `GET /api/v1/fiat/instructions/{instructionId}` | `get_instruction_status` |
| Submit settlement evidence | `POST /api/v1/fiat/settlement-evidence` | `submit_settlement_evidence` |
| Settlement status | `GET /api/v1/fiat/settlements/{instructionId}` | `get_settlement_status` |
| Transaction status | `GET /api/v1/fiat/transactions/{instructionId}` | `get_transaction_status` |
| Reconciliation | `GET /api/v1/reconciliation/{instructionId}` | `get_reconciliation` |

## Onboarding steps

1. Generate the sender signing key (private key straight into Key Vault):
   `python Scripts/ops/aceudo_gab_h2h_keygen.py --out out/gab --key-vault <vault>`
2. Send GAB `out/gab/gab-h2h-signing-public.pem` and the `keyId` from
   `out/gab/gab-h2h-onboarding.json`. Never send the private key.
3. Receive the sender ID and institutional credential over the agreed secure
   channel; store as Key Vault secrets `ACEUDO-GAB-H2H-SENDER-ID` and
   `ACEUDO-GAB-H2H-API-CREDENTIAL`.
4. Confirm the open items below with GAB and adjust the client if they differ.
5. Run `python -m korenet_infrastructure.banking_rails.aceudo_gab_h2h probe`;
   expect `REACHABLE_AUTH_ENFORCED`.
6. Agree test currency, amount, beneficiary and reference with GAB in writing,
   fill the runbook `scope`, and run the controlled integration test through
   the runbook.

## Environment (Key Vault via CSI)

| Variable | Purpose |
|---|---|
| `ACEUDO_GAB_H2H_BASE_URL` | Defaults to `https://h2h.aceudo.co.za` |
| `ACEUDO_GAB_H2H_SENDER_ID` | GAB-issued sender ID (sent as `X-GFS-Sender-Id`) |
| `ACEUDO_GAB_H2H_KEY_ID` | Key ID registered with GAB |
| `ACEUDO_GAB_H2H_SIGNING_KEY_PEM` | Ed25519 PKCS#8 private key |
| `ACEUDO_GAB_H2H_API_CREDENTIAL` | Sender credential |
| `ACEUDO_GAB_H2H_CREDENTIAL_SCHEME` | `Authorization` scheme, default `Bearer` |
| `ACEUDO_GAB_H2H_ENABLED` | Off by default; gates the two POST operations only |

## Open items to confirm with GAB

GAB's pack does not define these; the client's current choice is listed.

| Item | Current implementation |
|---|---|
| Signing profile | RFC 9421 HTTP Message Signatures, label `sig1`, `alg="ed25519"`, covering `@method`, `@target-uri`, `content-digest`, `x-gfs-sender-id`, `x-request-id`, `idempotency-key`; RFC 9530 `Content-Digest: sha-256` |
| Credential header | `Authorization: Bearer <credential>` |
| Sender header name | `X-GFS-Sender-Id` |
| Idempotency | `Idempotency-Key: instr-<instructionId>` |
| Instruction JSON | `instructionId, senderId, currency, amount, beneficiary{name, account, bank, bankCode?}, reference, orderingParty?, purpose?` |
| Evidence JSON | `instructionId, senderId, evidenceType, evidenceReference, amount, currency, documentSha256?, valueDate?` |
| Status vocabulary | settled = `SETTLED/COMPLETED/CREDITED`; reconciled = `MATCHED/RECONCILED`; failed = `REJECTED/FAILED/CANCELLED/RETURNED/REVERSED` |

## Controls

- Reads (four GET endpoints, `probe`) are unrestricted once the sender is provisioned.
- Both POSTs require `ACEUDO_GAB_H2H_ENABLED` plus a `GabSubmissionAuthorization`
  bound to the exact payload fingerprint (amount/beneficiary cannot change after
  approval), the runbook confirmation phrase, an approval envelope ID, distinct
  maker and checker, PNR armed and kill-switch clear.
- Writes are never auto-retried. A timeout or 5xx on a POST raises
  `GabAmbiguousSubmission`: query status first and reuse the same Idempotency-Key.
- Every request and response emits a correlationId-tagged event on
  `korenet-banking`; every failure and blocked transmission goes to
  `korenet-payment-errors`. Account numbers are masked in events.

## Settlement truth

An accepted instruction does not confirm receipt of funds.
`assess_beneficiary_credit` returns `BENEFICIARY_CREDIT_VERIFIED` only when GAB
reports the settlement as settled, reconciliation is matched, and an independent
statement line from another channel agrees on amount, currency and reference.
Every other state (`INSTRUCTION_NOT_SETTLED`, `SETTLEMENT_REPORTED_UNRECONCILED`,
`RECONCILED_PENDING_INDEPENDENT_EVIDENCE`, ...) leaves credit unverified.
