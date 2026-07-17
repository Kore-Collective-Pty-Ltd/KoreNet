# Vector Zulu (VZ) — KoreNet Integration Welcome Pack

> **STATUS: FINAL v1.0 (2026-07-06).** G1 (VZ verified) and G2 (validation-endpoint pattern)
> are cleared. The `POST /api/v1/koreid/verify-lineage` Phase-4 endpoint is **deployed and
> live-verified** on `benjii-prime.korenet.cloud`. This document contains **no** credentials,
> connection strings, certificates, webhooks, or KoreID code-table values by design — do not
> add secrets; VZ's credentials are provisioned to its **own** identity through the secure flow
> (see §3), never written into this file or the welcome zip.

---

## 0. Purpose & scope

This pack onboards the **Vector Zulu (VZ)** adapter to the KoreNet integration surface so
VZ can translate external events and post them back to KoreChain via KoreOracle, emit to
EventBus, and raise alerts — **without VZ ever holding KoreNet's shared secrets or internal
identity tables**. VZ authenticates *as itself* and validates KoreIDs *by calling us*.

The VZ adapter is reported built against Phases 2, 3, 4, and 8 of the runbook. This pack
covers Phase 0 (validation/enablement) and the secure way to satisfy the credential and
KoreID dependencies.

---

## 1. Onboarding gates (must clear before release)

| Gate | Owner | Status |
|---|---|---|
| **G1 — VZ identity verified** out-of-band (authenticated channel, not chat/email relay) | KoreNet operator | ☑ cleared by operator (2026-07-06) |
| **G2 — KoreID / GENESIS-07 data classification** decided (validation-endpoint vs. table share) | KoreNet operator + compliance | ☑ resolved — **validation-endpoint pattern** (no raw tables shared; see §5) |

This document is finalised only after G1 and G2 are cleared.

---

## 2. Security model (read first)

- **VZ never receives KoreNet's shared secrets.** No shared mTLS cert, no EventBus
  connection string, no Graph/SharePoint credential, no Teams webhook is handed to VZ.
- **VZ gets its own scoped identity** (dedicated Entra service principal / federated
  Workload Identity) with least-privilege RBAC on exactly the resources it must reach.
- **KoreID/GENESIS-07 stays server-side.** VZ validates KoreIDs by calling a KoreNet
  validation endpoint; the code tables and ledger-anchor internals are not distributed.
- **Every action is auditable.** VZ's emissions carry `correlationId` and are traceable;
  KoreNet-side, actions are LICK-signed and KoreChain-anchored.

---

## 3. Credential provisioning (secure — replaces "hand over the bundle")

Provisioned by the KoreNet operator through the standard flow; **delivered to VZ's own
identity, not into this document.**

1. **VZ service principal / Workload Identity** — created in the KoreNet tenant (or federated
   from VZ's IdP). Client certificate issued from the CA held in Key Vault; delivered to VZ
   via the approved secret-distribution channel (scoped Key Vault access or time-limited
   secure transfer). *VZ authenticates as VZ; it never receives another agent's cert.*
2. **EventBus (Service Bus)** — grant VZ's SP `Azure Service Bus Data Sender` on **only** the
   specific topics VZ must emit to. VZ connects via its own identity + the namespace FQDN.
   *No shared connection string.*
3. **Graph / SharePoint (Phase 6)** — VZ's SP granted the minimum Graph application
   permissions for the specific document library; consented by an admin. *No shared creds.*
4. **Teams alerts (Phase 8)** — VZ posts via its own provisioned channel/app identity to the
   Infrastructure or Integration channel. *No shared webhook URL.*

> Checklist items 1–4 produce VZ-scoped access. When all four are green, VZ is credential-live
> with zero shared secrets in circulation.

---

### 3.5 mTLS client-certificate trust -- the G2 CA (api.korenet.cloud handshake)

If VZ's client sees a TLS handshake failure / HTTP 400 against `api.korenet.cloud`, the cause
is a **CA trust mismatch on the KoreNet edge**, not a defect in VZ's client. Diagnosis
(2026-07-08):

- The `api.korenet.cloud` ingress trusts exactly one **KoreNet mTLS CA G2** -- Subject Key
  Identifier **`B9:91:59:F7:4C:8D:57:C4:E9:EB:E2:92:4A:AC:00:22:91:C8:07:FE`**. This CA is
  present consistently in both ingress trust stores; it is the CA already delivered in VZ's
  onboarding bundle, and it is the correct one to pin.
- A VZ client certificate was mis-issued from a **second, non-deployed** CA that shares the
  same subject `CN=KoreNet mTLS CA G2` but a **different key** -- SKI
  `37:19:FB:E4:5F:5D:33:9C:A0:B4:63:17:19:DD:7D:E4:EF:D4:F7:B1`. The edge does **not** trust
  this CA, so the client-cert verification (and therefore the handshake) is rejected.

**Why sending the `37:19...` CA cert does not fix it:** the mismatch is on the **server trust**
side. The edge's client-CA bundle contains only the `B9:91:59:F7` G2 CA; a client cert chaining
to `37:19:FB:E4` fails verification regardless of which CA file VZ holds locally.

**Resolution (KoreNet-side action):** VZ is **re-issued a client certificate off the deployed
`B9:91:59:F7` G2 CA** through the secure provisioning flow (see 3.1). The re-issue uses the CA
private key held in Key Vault and is performed by the KoreNet operator; the new cert is
delivered to VZ's own identity -- never pasted into this document. Once re-issued, VZ's cert
chain roots to `B9:91:59:F7` and the `api.korenet.cloud` mTLS handshake succeeds. (KoreNet is
separately consolidating the duplicate `CN=KoreNet mTLS CA G2` CAs so a client cert can never
again be minted off the non-deployed key.)

> The Subject Key Identifiers above are public certificate fingerprints (safe to quote). No
> private key and no certificate bundle is included here -- see 9.

---
## 4. EventBus contract (structure only)

VZ emits an event envelope on every action (per runbook). Envelope fields VZ must populate:

```jsonc
{
  "correlationId": "<uuid>",        // required — traces the action end-to-end
  "causationId":   "<uuid>",        // the event that caused this one
  "tenantId":      "<tenant>",      // VZ's tenant scope
  "source":        "vector-zulu",   // fixed source id for VZ
  "severity":      "LOW|MEDIUM|HIGH|CRITICAL",
  "timestamp":     "<ISO8601 UTC>",
  "type":          "<event-type>",
  "payload":       { /* event body */ }
}
```

**Error-routing topics** (route by category — from KoreNet doctrine):

| Category | Topic |
|---|---|
| Payment | `korenet-payment-errors` |
| Settlement | `korenet-settlement-errors` |
| Compliance | `korenet-compliance-errors` |
| Infrastructure / network | `korenet-infrastructure-errors` |
| Vault / auth / token | `korenet-vault-errors` |

### 4.1 VZ's emit target (least privilege)
VZ emits to a **dedicated, isolated partner topic** — it is **not** granted send on any core
error/settlement topic above:

- **Namespace:** `korenet-servicebus` (RG `korenetprod`)
- **Topic:** `integration-partners` (VZ's `Azure Service Bus Data Sender` grant is scoped to
  **only** this topic; provisioned to VZ's own identity — see §3.2)

The core error-routing topics above are shown for reference (how KoreNet routes internally); VZ
does not publish to them directly. KoreNet fans VZ's `integration-partners` events into the
appropriate internal topics on its side.

---

## 5. KoreID validation (validation-endpoint pattern — no tables shared)

**Phase 4 requirement** ("KoreID validation traces back to GENESIS-07") is satisfied by VZ
**calling a KoreNet validation endpoint** — VZ never holds a registry or code tables.

### 5.1 Important: the canonical KoreID scheme has no hex lookup tables
The canonical KoreID format is:

```
KID-<TYPE>-<DOMAIN>-<DATE>-<HASH>
   TYPE   record-type token   (A-Z0-9, 2-8 chars)  e.g. TXN, SLP, DOC, ACC, AGT
   DOMAIN business-domain token (A-Z0-9, 2-10 chars) e.g. PAY, SETTLE, LEDGER, VAULT
   DATE   UTC date YYYYMMDD
   HASH   first 16 hex of sha256 over the canonical payload + parent link
```

`TYPE`/`DOMAIN` are **free-form tokens**, not enumerated `kore_treasury` / `kore_network` /
`kore_currency` **hex code tables** — those tables are **not part of this primitive**, so there
are no "hex values" to hand over. Validation is by re-derivation of the HASH, not a table lookup.
GENESIS-07 is the public chain-root token (`GENESIS_ROOT`), not a secret. **VZ builds against the
format; it validates by calling the endpoint below.**

### 5.2 Endpoint — `POST /api/v1/koreid/verify-lineage` (live on benjii-prime)
Single read-only call. Returns only the submitted id's own routing tokens; leaks no other
identity and no table. Fail-closed (malformed/tampered → `false`, never raises).

**Request** (minting inputs are optional; supply all three to get the integrity + GENESIS-07 check):
```jsonc
{
  "kore_id": "KID-TXN-PAY-20260706-56429a64e5e510fd",  // required
  "type":    "TXN",            // optional }
  "domain":  "PAY",            // optional } supply together to check integrity
  "payload": { /* record */ }, // optional } + GENESIS-07 anchoring
  "parent":  "GENESIS-07"      // optional, default GENESIS-07
}
```

**Response:**
```jsonc
{
  "kore_id": "KID-TXN-PAY-20260706-56429a64e5e510fd",
  "structurally_valid": true,
  "routing": { "type": "TXN", "domain": "PAY", "date": "20260706" },
  "genesis_root": "GENESIS-07",
  "integrity_checked": true,          // whether inputs were supplied
  "integrity_verified": true,         // hash re-derives from supplied inputs
  "genesis_anchored": true,           // true ONLY when parent==GENESIS-07 AND integrity ok; null if not checked
  "reason": "integrity verified; anchors directly to GENESIS-07"
}
```

**Phase-4 rule for VZ:** treat a KoreID as GENESIS-07-anchored **only** when the response has
`integrity_verified: true` **and** `genesis_anchored: true`. A non-genesis parent returns
`genesis_anchored: false` (it anchors only if its parent chain does); tamper/wrong-inputs returns
`integrity_verified: false`.

Companion read-only endpoints already available: `POST /api/v1/koreid/validate` (structure only)
and `POST /api/v1/koreid/verify` (boolean integrity check).

> If G2 later decides raw tables must be shared for some other reason, they'd be sourced from the
> authoritative registry and delivered via controlled channel — never fabricated, never in this file.
> The validation-endpoint pattern above means that isn't needed for Phase 4.

---

## 5.3 Mint auth-code, UETR, and the payment-mirror lifecycle

Follow-up adapter answers (authoritative; sourced from the KoreNet codebase, not fabricated):

### Stablecoin mint `--auth-code`
`--auth-code` is a **separate issuer authorization token** (issuer auth for USDC/USDT minting),
format `AUTH-VZ-MINT-<period>`. It is **not** the incoming payment's KoreID and **not** the LICK
signature (LICK is applied separately to the request body). The runbook value `AUTH-VZ-MINT-2026Q2`
is a **placeholder** — the live issuer auth-code is delivered to VZ's own identity through the
secure provisioning channel (§3), never hardcoded in docs.

### UETR — provenance and passthrough
UETR is a canonical **SWIFT gpi UUID v4** (lowercase, hyphenated, 36 chars; mandatory on every
transfer). Per SWIFT the **sending bank generates it** and **KoreNet passes it through** on the
payment feed. VZ **does not mint a new UETR** — it validates/normalizes the one it receives (reject
non-v4). Generate a fresh UUID v4 only if the feed genuinely lacks one.

### Payment-mirror lifecycle (all keyed by the same UETR)
For `mirror mint --uetr <UETR>` use the **source payment's UETR** so the mirror links 1:1 to the
original payment. The lifecycle `mint` -> `settle` -> `redeem` -> `burn-sell` -> `close` is keyed by
that **same UETR** end-to-end (`payment-mirror/*`), each step LICK-signed. Never assign a second
UETR to a payment that already has one.

## 6. KoreOracle inbound (Phase — post translated events to KoreChain)

VZ POSTs translated external events to the KoreOracle inbound endpoint; KoreOracle anchors
them onto KoreChain.

> _Inbound endpoint path + contract schema + auth (VZ's own identity): **provided during
> onboarding once G1 clears.**_ (Not fabricated here — supplied from the authoritative
> integration spec through the secure channel.)

---

## 7. Runbook phase map

| Phase | What it needs | How it's satisfied (secure) |
|---|---|---|
| **0 — Validation / enable** | VZ identity live | §3 provisioning (VZ's own SP) |
| **2 / 3** | Event translation + emit | §4 EventBus contract, VZ-scoped Sender |
| **4** | KoreID → GENESIS-07 validation | §5 validation endpoint (no tables shared) |
| **6** | Document logging | §3.3 VZ Graph/SharePoint SP |
| **8** | Error alerts | §4 error topics + §3.4 VZ Teams identity |

---

## 8. What VZ provides / receives

**VZ provides:** its IdP details (for federation) or accepts a KoreNet-issued SP; the CSR /
public key for its client cert; the list of topics/permissions its adapter requires.

**VZ receives (via secure channel, not this doc):** its own client cert + identity, the
scoped RBAC grants, the validation + inbound endpoint specs, and the KoreID *format* spec.

---

## 9. Explicitly NOT in this pack (never will be)

- mTLS cert bundles / private keys
- EventBus / Service Bus connection strings
- Graph / SharePoint API credentials
- Teams webhook URLs
- KoreID lookup **code-table values** (event-type / treasury / network / currency hex)
- GENESIS-07 validation internals

These are delivered to VZ's own identity through secure provisioning, or kept server-side
behind the validation endpoint — by design.

---

*Draft prepared for KoreNet operator review. Finalise after G1 (VZ verified) and G2 (KoreID
classification). No secrets or fabricated values are present in this document.*
