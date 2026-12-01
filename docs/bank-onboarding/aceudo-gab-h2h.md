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
| Submit GFS instruction | `POST /api/v1/fiat/instructions` | `submit_instruction` (provisional schema), `submit_fiat_credit_instruction` (Rev-3 FIAT_CREDIT) |
| Build Rev-3 payload | - | `build-fiat-credit` CLI / `fiat_credit_instruction_payload` |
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
4. Run `python -m korenet_infrastructure.banking_rails.aceudo_gab_h2h probe`;
   expect `REACHABLE_AUTH_ENFORCED`.
5. Run `python -m korenet_infrastructure.banking_rails.aceudo_gab_h2h auth-check`
   (one signed nonfinancial GET of `/api/v1/fiat/instructions/connectivity-check`).
   Expect HTTP 404 `GFS_NOT_FOUND` and verdict
   `SIGNED_REQUEST_ACCEPTED_PENDING_GAB_AUDIT_MATCH`. Send GAB the status,
   error code, `gabCorrelationId` and `sentAtUtc`; authentication is confirmed
   only when GAB matches them in its authentication audit. A 409 is a nonce
   replay, not a pass; rerun to get a fresh nonce. On a Cloudflare 403 send GAB
   only the time, status and `cfRay`.
6. Agree test currency, amount, beneficiary and reference with GAB in writing,
   fill the runbook `scope`, and run the controlled integration test through
   the runbook.

## Environment (Key Vault via CSI)

| Variable | Purpose |
|---|---|
| `ACEUDO_GAB_H2H_BASE_URL` | Defaults to `https://h2h.aceudo.co.za` |
| `ACEUDO_GAB_H2H_SENDER_ID` | GAB counterparty ID, `KORE-COLLECTIVE-PTY-LTD` |
| `ACEUDO_GAB_H2H_KEY_ID` | Key ID registered with GAB; must match the signing key (checked locally, not sent) |
| `ACEUDO_GAB_H2H_SIGNING_KEY_PEM` | Ed25519 PKCS#8 private key |
| `ACEUDO_GAB_H2H_API_CREDENTIAL` | GAB-issued GFS credential (43 chars, `A-Za-z0-9_-`) |
| `ACEUDO_GAB_H2H_ENABLED` | Off by default; gates the two POST operations only |

## GFS1 wire contract (confirmed by GAB)

GAB's deployed verifier accepts GFS1 only; RFC 9421 `Signature-Input` /
`Signature` and RFC 9530 `Content-Digest` are not parsed. GAB selects the
public key by counterparty ID (no `keyid` parameter).

| Header | Value |
|---|---|
| `Authorization` | `GFS <counterpartyId>.<issued-credential>` |
| `X-GFS-Timestamp` | Unix seconds, 10 digits, within +/-300 s of GAB |
| `X-GFS-Nonce` | fresh per request, 16-128 of `A-Za-z0-9_-`, never reused |
| `X-GFS-Signature` | standard Base64 Ed25519 signature over the signing base |
| `Idempotency-Key` | POST only, `instr-<instructionId>` / `evid-...`; absent on GET |

Signing base: seven UTF-8 lines joined with LF, no trailing LF:
`GFS1`, method, exact path, timestamp, nonce, Idempotency-Key (empty for GET),
lowercase hex SHA-256 of the raw body bytes (empty body for GET). The client's
signatures match GAB's `kore-gfs1-sign.cjs` helper byte for byte.

GAB errors use `{"error": {"code": "GFS_...", "correlationId": "GFC-...",
"message": ...}}` with an `X-Correlation-ID` header; the client records both.

## Rev-3 FIAT_CREDIT contract (GAB beneficiary-activation pack, 2026-11-02)

The deployed GAB contract confirmed in the Rev-3 pack uses a different body
than the provisional `GfsInstruction` schema:

```json
{
  "externalReference": "KORE-CYRUS-USD-9500000-20261102-01",
  "instructionType": "FIAT_CREDIT",
  "currency": "USD",
  "declaredAmount": "9500000.00",
  "beneficiary": {"accountNumber": "GAB-LGR-CYRUS-USD-201516062407"},
  "sender": {"institutionId": "KORE-COLLECTIVE-PTY-LTD"}
}
```

`build-fiat-credit` prints the exact payload and the `payloadFingerprint` the
approval envelope must bind to. `submit-fiat-credit` POSTs it under the same
gate (`ACEUDO_GAB_H2H_ENABLED` + `GabSubmissionAuthorization`); the Idempotency-Key
is supplied explicitly (the pack proposes `KORE_CYRUS_USD_9500000_20261102_01`).
Production runbook: `config/runbooks/RB-ACEUDO-GAB-FIAT-CREDIT-001.yaml`.
Prepared payload + fingerprint:
`deliverables/bank-onboarding/2026-11-07/gab-usd-9500000-approval-binding.json`.

## Open items to confirm with GAB

GAB has not defined these; the client's current choice is listed.

| Item | Current implementation |
|---|---|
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
