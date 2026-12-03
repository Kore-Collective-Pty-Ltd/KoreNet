# OMEGA777 Wave 0/4 — RTN institutional evidence binding (2026-12-02)

**Workstream:** Wave 4 (Return evidence) · directive §9, §16, §33 items 1–3
**Branch:** `fix/rtn-institutional-evidence-binding` (base `origin/main` `804b3f712c`)
**Status:** IMPLEMENTED_NOT_DEPLOYED — code + unit tests; no deployment, no runtime mutation.

## Findings (verified against `origin/main` source)

| ID | Finding | Location | Severity |
|---|---|---|---|
| RTN-01 | Beneficiary-credit facts recorded `authenticated: true` unconditionally — justified only by "arrives anchored from the bank node". The RTN endpoint accepts `Bearer,AgentApiKey`; no credential is bound to the issuing institution. | `RtnFinalityProjectionService.WalkAsync` | CRITICAL |
| RTN-02 | QGM `qgm.banktruth.candidate` drove a full beneficiary-credit walk. The candidate is derived from the same RTN callback (internal self-confirmation) and carries no amount, issuer or digest. | `RtnAckProjectionConsumer.OnTruthVerdictAsync` | CRITICAL |
| RTN-03 | Inferred evidence fields: payload hash `rtn:{koreId}`, issuer `RTN:unknown`, nostro ref `RTN-{bank}-CREDIT`, nostro balance from the record amount. | `RtnFinalityProjectionService` | HIGH |
| RTN-04 | Credit-fact amount/currency check was tautological — the same `input ?? record` value was passed as both the evidence and the expected identity. | `FinalityTruthGuards.RecordRtnEvidenceAsync` | HIGH |
| RTN-05 | Tracking rows minted with defaulted `Amount = 0` and `Currency = "ZAR"`. | `RtnFinalityProjectionService.MintEntityAsync` | HIGH |

## Remediation

- `RtnEvidenceAuthority` (new, pure policy): credit evidence is `Authenticated` only with an
  `RtnInstitutionalAttestation` (pinned mTLS or institution message signature) whose attested
  institution equals the evidence issuer, plus evidence-carried digest, amount and currency that
  equal the instruction of record exactly. Mismatches are `Contradicted` (nothing advances);
  missing authentication/fields are `Insufficient` (held at `INSTRUCTION_ACCEPTED`, reason recorded).
- Credit fact now carries the evidence's own amount/currency against the record identity.
- Observation facts (TransportAck/RailSettlement) are recorded only when the evidence names an
  observer and carries a digest — never synthesised.
- Nostro confirmation requires the nostro account of record; absent → flagged for human review.
- Mint refuses rows without a positive amount and ISO currency.
- QGM candidate/contradiction verdicts anchor tracking + audit only (`promoted = false`).

## Behavioural impact (owner awareness)

No inbound boundary currently produces an attestation, so **no RTN credit evidence will advance
beyond `INSTRUCTION_ACCEPTED`** after this change — including `FinalityAnchorResyncWorker` and
`Tools/finality-resync` replays of stored anchors. This is the truthful outcome: no
institution-authenticated credit evidence exists today.

## Open decisions / blockers

| ID | Decision required | Owner |
|---|---|---|
| DR-RTN-A | ~~Implement an institutional authenticator at the RTN boundary.~~ **Implemented (2026-12-02, follow-up):** RTN corridor message signatures — see "Corridor signature" below. Remaining: issue corridor certs, configure the CA PEM, and update corridor producers to sign. | Platform engineering |
| DR-RTN-B | ~~Unauthenticated `CREDIT_EVIDENCE` completes the transfer and confirms escrow.~~ **Implemented (2026-12-02, owner "continue and remediation"):** terminal outcomes require a verified corridor signature whose BIC equals the evidence `BankCode ?? BankId` (mismatch → `401 ISSUER_ATTESTATION_MISMATCH`). Unattested credit/rejection → `202`, `held = UNATTESTED_TERMINAL_EVIDENCE`, recorded + projected, no status change, no escrow, no ledger legs, no QGM bank-truth feed. Unattested early ACK never releases escrow. | Platform engineering |
| DR-RTN-C | ~~`14fac7aa92` deleted the RTN ledger-posting lifecycle.~~ **Restored behind attestation:** settlement legs (credit) and reversal legs (rejection) post only on attested evidence; posting acceptance (status-only) restored unconditionally; `MovementStatus = "DISPATCHED"` restored on RTN transfer registration. | Platform engineering |
| SEC-PF-01 | ~~`PaymentFinalityController` POST transitions have no `[Authorize]` policy.~~ **PR #8918:** `PaymentFinalityTransition` policy on all 13 state-changing actions. Maker-checker remains a follow-up. | Owner (review/merge) |
| GW-01 | ~~Transaction-scoped finality diagnostics (§28) are unimplemented.~~ **Implemented:** read-only `treasury.finality_status` gateway tool calls `GET /api/v1/finality/uetr/{uetr}` and returns canonical `PaymentFinalityStatus`. The gateway also retains `treasury.transaction_status` for Fabric route/transaction observations; the two sources are never conflated. | Platform engineering |

## Corridor signature (DR-RTN-A follow-up)

Verified against the live PKI (read-only): `korenet-bank-client-ca` signs the client certificate
KoreNet presents **to** banks and is explicitly barred from inbound trust; the BIC is not carried in
any certificate. Inbound proof of origin therefore comes from the bank corridor **workload**, using a
KoreNet mTLS CA G3 certificate:

- Corridor workload certificate: DNS SAN `{bic}.rtn-corridor.korenet.cloud`, `client auth` +
  `digital signature`, issued by `korenet-mtls-ca-g3`
  (`Infrastructure/k8s/pki/40-rtn-corridor-signing-certificates.yaml` — CEKOSKBX, EFGBLULL, SGBDBHB2).
- The producer signs `"{unixSeconds}\n{sha256hex(body)}"` and sends `X-Rtn-Corridor-Certificate`
  (base64 DER), `X-Rtn-Timestamp`, `X-Rtn-Signature`. Signature over the exact body proves key
  possession — no reliance on proxies forwarding client certificates (several `api.korenet.cloud`
  ingresses run `auth-tls-verify-client=off`, so a forwarded certificate header is not proof).
- `POST /api/settlement/callback/rtn` verifies before any mutation: chain to the configured CA,
  validity, clientAuth, single corridor SAN, ±300s window, signature. Invalid → `401`, audited and
  published to `korenet-settlement-errors`. Absent → evidence processed unattested (credit held).
  Verified → `RtnInstitutionalAttestation` (`InstitutionMessageSignature`, corridor BIC) is passed to
  the projection, which still requires the attested BIC to equal the evidence `BankCode`.
- Evidence economics are no longer borrowed from the instruction of record: `Amount`/`Currency` are
  only what the evidence carried; `InstructionAmount`/`InstructionCurrency` are used for minting.

Activation steps (deployment — not performed): apply the corridor Certificates; set
`Rtn:CorridorTrust:CaCertificatePem` (G3 public certificate) on korenet-api; update corridor
producers to sign with `RtnCorridorSignature.Sign`. Hardening: restrict `*.rtn-corridor` issuance to
`bank-*` namespaces via cert-manager approver-policy.

## Verification

`dotnet test KoreNet.API.Tests --filter RtnEvidenceAuthorityTests` — 9/9 pass.
`RtnCorridorSignatureTests` + controller signature tests — pass (forged signature refused before
mutation; valid signature attests credit with evidence-only economics).
`SettlementCallbacksRtnTests` + `RtnCorridorSignatureTests` + `RtnEvidenceAuthorityTests` — 51/51
pass after DR-RTN-B/C (includes unattested credit held, unattested rejection held, unattested early
ACK not released, cross-bank signature refused).
