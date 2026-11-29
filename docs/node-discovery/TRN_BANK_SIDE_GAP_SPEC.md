# TRN Bank-Side Integration — Gap Spec

Date: 2026-11-28. Status: analysis + build spec. Basis: owner directive in
Devin session — the target TRN architecture has five elements; this document
specifies what exists, what is missing, and what must be built for each.

Verification basis: `services/bank-agent-node/bank_agent/` (app.py, pairing.py,
forward.py, rtn.py, e2e.py), live deployment envs across the regional
`aks-korenet-banks-*` clusters, and the independent analysis in
`docs/node-discovery/VAULT_AND_BANK_HANDSHAKE_COMPARISON.md`.

## Scoreboard

| # | Element | Status as deployed |
|---|---|---|
| 1 | Bank proxy adapter | **Absent** — archetype exists in `fnb-edge` only |
| 2 | Delegated KSSCP authorisation interface | **Present KoreNet-side** — delegation is currently self-issued |
| 3 | Bank-controlled messaging transport | **Absent** — all transports are KoreNet-controlled |
| 4 | External posting handover mechanism | **Internal only** — nothing crosses to a bank |
| 5 | Return path for authenticated bank receipts | **Authenticated but self-attested** — HMAC keyed with KoreNet-side secret |

The deployed TRN is a KoreNet-internal observation conduit: events flow
KoreNet -> node -> back into KoreNet's confirmation layer, with KSSCP pairing
deciding whether evidence is stamped `BANK_DELEGATED` or
`INTERNAL_OBSERVATION`. The dependency order for closing the gaps is
**2 -> 1/3 -> 4 -> 5**, and roughly 80% of the effort is per-bank commercial /
credential onboarding, not code.

---

## Element 1 — Bank proxy adapter

### Exists
`services/fnb-edge` + `fnb_transport.py` is the archetype: client-cert mTLS or
allowlisted-AP/ASN origin plus OAuth2 client credentials against the bank's
real API, read-only scope by design, fail-closed at the request boundary
(503 + `unmetRequirements`) when credentials are absent. FNB-specific, one-off.

### Missing / to build
- A generic **bank-proxy-adapter module** inside the bank-agent-node image:
  per-bank connector config (endpoint, auth mode — mTLS / OAuth2 client
  credentials / EBICS / SFTP+MultiCash / host-to-host), credential resolution
  from Key Vault / Workload Identity — never inline, never in env literals.
- Per-bank adapter profiles. Most USETTL members expose no programmable API;
  for many the only channels are SWIFT MT/ISO 20022 via bureau, or EBICS in
  Europe. Profiles must be declarative so onboarding a bank is config, not code.
- Fail-closed posture identical to fnb-edge: no credential -> surface
  `unmetRequirements`; simulated connectivity is forbidden.
- Cost driver is bank-side onboarding (credential issuance, IP allowlisting,
  RMA), not code.

## Element 2 — Delegated KSSCP authorisation interface

### Exists
Real and deployed: `pairing.py` fail-closed enforcement,
`config/ksscp/pairing-manifest.schema.json`, `KoreQuantumHandshake` registry
validation, the 8-stage `WhitelistAutomationService` onboarding pipeline,
pairing manifests mounted fleet-wide (74 korenet-ns nodes + desks).

### Missing / to build
- **Bank-side countersignature.** Pairing manifests are minted by KoreNet's own
  BankNodeBootstrap — the "delegation" is currently self-issued. True delegation
  requires the bank (or its mandated signer) to sign/attest the manifest, and
  KSSCP to verify that signature against a bank-registered trust anchor.
- A **bank trust-anchor registry** — bank root keys/certificates, distinct from
  the KoreNet-internal trust anchors in use today.
- Renewal/revocation with bank participation (re-issuance is currently
  unilateral; expiry is already enforced).

## Element 3 — Bank-controlled messaging transport

### Exists
Nothing bank-controlled. Current transports: pull from `rail-events` on
`korenet-servicebus` (KoreNet), push from universal-settlement (KoreNet),
edge-to-edge direct/QSM mesh (KoreNet).

### Missing / to build — per bank tier
- **SWIFT-connected banks**: the bank-controlled transport already exists in
  the real world — SWIFT FIN/ISO 20022 with RMA. Missing is KoreNet's RMA
  relationships plus a SWIFT connectivity layer (Alliance/bureau integration).
  Commercial/RMA workstream, not code.
- **EBICS banks (Europe)**: EBICS host client — the bank controls the host,
  KoreNet connects as subscriber. Requires EBICS client implementation and
  per-bank subscriber onboarding (INI/HIA key exchange, bank-signed activation
  letters — the physical-postage workflow).
- **API banks (FNB pattern)**: bank's own API — same as element 1.
- **H2H file channels**: SFTP/MultiCash ingest; the CSOB/SGBD/EFG rail agents
  implement this in read-only form — the pattern generalises.
- Architectural requirement: bank-controlled means the bank can cut the channel
  unilaterally — channel silence must be a first-class signal (Q.U.E.S.T.
  silence detection already exists for this).

## Element 4 — External posting handover

### Exists
Internal handover only: `register_rtn_transfer` + `post_rtn_evidence` to
universal-settlement `/transfers`, BANK_API statement forwarding to the
inward-confirmation-ingestor. All targets are internal KoreNet services.

### Missing / to build
- A defined **handover contract**: the point where KoreNet's custody of an
  instruction ends and the bank's begins. In ISO 20022 terms KoreNet produces
  `pain.001`/`pacs.008`; the bank's debtor-agent acceptance of it IS the
  handover event.
- Transport-dependent handover mechanics: EBICS upload order types (CCT),
  H2H file drop + bank ACK file, or API payment-initiation POST with
  bank-issued consent/idempotency semantics.
- **This is the money-movement boundary** — approval envelope, execution
  intent, PNR preflight, immutable confirmation phrase. `rtn.py`'s evidence
  machinery is the correlation skeleton; no leg today crosses to a bank.
- Bank acknowledgement semantics per scheme: pain.002 status reports,
  pacs.002, MT900/MT910 confirmations.

## Element 5 — Return path for authenticated bank receipts

### Exists
HMAC-authenticated channel into the ingestor (`forward.py`), HMAC-verified
peer envelopes (`e2e.py`) — but both are keyed with `ICI_WEBHOOK_SECRET`, a
KoreNet-side shared secret. Self-attested.

### Missing / to build — authentication method per owner directive
The receipt authentication uses **the inbound-ingestor method**: the exact raw
payload is hashed — HMAC-SHA256 hex over the byte-exact raw body, no
re-serialisation, no canonicalisation, no rounding — transported in the
signature header (`X-Postman-Signature` / `X-KoreNet-E2E-Signature` pattern)
and verified against the stored key before any processing. What changes versus
today is **whose key**:

- **Per-bank receipt secrets**, issued during bank onboarding and stored in
  Key Vault per bank (`<bic>-receipt-webhook-secret`), never a shared
  fleet-wide key. Verification resolves the key by claimed bank identity and
  fails closed when no key exists or the digest mismatches.
- Byte-exactness is the security property: the verifier must hash the raw
  request body as received — any middleware that re-serialises JSON breaks
  the digest. The ingestor already implements this discipline; the same
  implementation is reused, with per-bank key resolution swapped in.
- Receipts that verify are forwarded as `BANK_API` statements with
  `issuance=BANK_DELEGATED`; anything unverifiable may still be recorded but
  is stamped `INTERNAL_OBSERVATION` and must never be presented as bank-issued
  (the existing provenance gate in `pairing.py`).
- Where a transport carries stronger native proof (EBICS ES signatures, SWIFT
  message authentication), that proof is recorded as additional evidence — but
  the uniform ingestor hash discipline remains the channel authentication.
- Ingested receipt types: pain.002/pacs.002/MT900/MT910/camt.054 parsers
  feeding the inward-confirmation-ingestor; chain of custody receipt ->
  evidence envelope -> RTN correlation -> terminal settlement status. The
  `rtn.py` evidence machinery is already shaped for this input.

---

## Implementation order

1. **Element 2** — bank trust-anchor registry + manifest countersignature
   verification (foundation for everything else).
2. **Elements 1/3** — channel establishment per bank tier; dominated by
   per-bank commercial/credential onboarding.
3. **Element 4** — handover contract + transport mechanics; fully gated
   money-movement boundary.
4. **Element 5** — per-bank receipt secrets + byte-exact payload-hash
   verification into the ingestor; closes the evidence loop.
