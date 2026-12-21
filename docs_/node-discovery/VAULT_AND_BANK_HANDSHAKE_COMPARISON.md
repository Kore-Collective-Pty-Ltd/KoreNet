# Vault vs Bank Handshake — What Each Mechanism Actually Establishes

The word "handshake" is used for **five different mechanisms** in this codebase.
They are not interchangeable. Only one of them involves a bank-controlled
endpoint, and none of them alone proves a payment was credited or that a bank
accepted a relationship.

| Mechanism | Where | What it actually does | Establishes internal trust? | Establishes external/bank trust? | Authorises |
|---|---|---|---|---|---|
| **KIP live sequence "handshake"** | `KoreNet.API/Services/KipLiveSequenceRunner.cs` + `KipLiveSequenceController.cs` | Logs `KipSovereign.vault-pairing-verify` to the internal audit trail; returns success if `vaultId` is non-empty. **No external call.** `[AllowAnonymous]`; defaults to Standard Bank values; `FailGate` defaults `false`. Bypassable by `KIP_SKIP_LIVE_HANDSHAKE` / override headers. | Writes an internal audit record only | **NO** | Nothing beyond the audit record |
| **KSSCP `KoreQuantumHandshake`** | `src/KoreNet.Ksscp/Trust/KoreQuantumHandshake.cs` | Validates a `HandshakeContext` against **provisioned registries**: cert status/thumbprint/expiry, node registered+unrevoked+cert-bound, AP→participant resolution, sovereignty boundary, mandate, delegation, constitutional policy. Returns `Trusted`/`TrustedWithLimitations` + `GrantedOperations` (delegation ∩ requested). | **YES** — real institutional/scope trust | **NO** — does not open a connection to a bank endpoint | The **delegated operation subset** (scoped internal authorisation) |
| **FNB agent↔bank-node handshake** | `services/fnb-agent-node/handshake.py`; `services/fnb-agent-node/app.py` (`/api/v1/fnb/agent/handshake`); `services/fnb-bank-node/app.py` | Capability/version negotiation between two **KoreNet-internal** peers (Agent.Node ↔ bank-facing node). Explicitly **not** an authentication mechanism — auth is expected to be mTLS + bank OAuth *before* the body is read. | YES — internal peer negotiation | **NO** — peers are both KoreNet-operated | Negotiated operations subset (observation/statement/balance/ack/reconcile); payment initiation/posting/etc. explicitly forbidden |
| **`fnb-edge` transport auth** | `services/fnb-edge/app.py` + `fnb_transport.py` | The real bank-facing leg: client cert (mTLS) or allowlisted AP/ASN origin + OAuth client credentials to `api.p.fnb.co.za`. Fails closed at the request boundary (503 + `unmetRequirements`) when creds absent. | n/a | **YES — when credentials are present and accepted** (UNVERIFIED whether they are) | Whatever the bank-issued credential grants (read-only scope by design) |
| **`QuantumHandshake.Module` (separate service)** | `QuantumHandshake.Module/Program.cs` | In-memory sessions; random "shared secrets"; `ValidateQuantumSignature` checks **decoded byte lengths only** — not cryptographic validity; advertised algorithm not implemented. | **NO** (fake) | **NO** | Nothing — must not be used for trust decisions |
| **UV-LICK handshake script** | `execute_uv_lick_handshake_v3_armed.py` | Generates signatures locally, marks every propagation target `PROPAGATED` without contacting them, computes local hashes, writes a result file. Fallback HMAC key is a placeholder. | self-attested only | **NO** | Nothing — its output is not external-trust evidence |

---

## 1. What the "vault handshake" actually is

The deployable artefact behind vault pairing is a **pairing manifest**, not a
wire protocol. See `config/ksscp/pairing-manifest.schema.json`: it carries bank
node ID, edge node ID, both tenants, trust anchor, mandate, delegation, pairing
certificate thumbprint, allowed operations/message types, ledger/settlement/
communication scopes, jurisdiction, issue time, and expiry. It is **identity and
scope — not credentials**.

At runtime the KSSCP path is:

```
BankOnboardingRequest
  → WhitelistAutomationService.ProcessAsync   (stages 1-8: institution→mandate→sovereignty→AP→cert→consent→policy→allowlists)
  → registries.Node.PutAsync(BN-<inst>)       (9. node-registered)
  → NodeCapabilityDiscovery                   (10. declared ∩ delegated)
  → registries.Trust.PutAsync(NodePairingIdentity PAIR-<bn>-<edge>)  (11. trusted-pairing)
  → KoreQuantumHandshake.ExecuteAsync         (12. "operational-connectivity")
```

`KoreQuantumHandshake` validates the *context claims* against the KSSCP
registries. Its `Trusted` verdict means: *the institution's provisioned
certificate, node, mandate, delegation, and scope are consistent and within
policy.* It does **not** mean a bank endpoint was contacted or accepted the
session. `GrantedOperations` = `delegation.Operations ∩ RequestedOperations` —
so what it authorises is the **internal delegated-operation subset**, bounded by
the delegation, never wider.

**Conclusion: the vault/KSSCP handshake establishes INTERNAL trust.** It
authorises the scoped operations the institution's delegation grants. It does
not, by itself, establish that a bank-controlled endpoint is reachable, accepts
the credential, or has granted anything.

## 2. What the FNB bank handshake actually is

The FNB pair is KoreNet-internal on both sides:

- `fnb-bank-node` is **KoreNet software, not software hosted inside FNB** — a
  KoreNet-operated outbound peer descriptor and inbound callback terminator.
  Without FNB-issued credentials it reports pending states and refuses callbacks
  with 503.
- `fnb-agent-node` is the internal consumer/reconciler.
- Their mutual handshake (`POST /api/v1/fnb/agent/handshake` and
  `POST /api/v1/fnb/bank-node/handshake`) negotiates protocol version, schema
  version, and supported operations. It is explicitly **not** an authentication
  mechanism — authentication (mTLS + bank OAuth) is expected to have already
  happened before the body is read.

**Conclusion: the FNB node handshake is internal peer negotiation.** The actual
bank trust for FNB is the `fnb-edge` transport credential (mTLS / allowlisted
origin + OAuth) — which is `optional: true` in the manifest and whose
acceptance by the bank is `UNVERIFIED`.

## 3. Where real bank trust would come from

For an **external** bank relationship you need a distinct leg that none of the
internal handshakes provide:

| Requirement | Mechanism present? | Evidence |
|---|---|---|
| Bank-issued credential (OAuth client / mTLS cert) | wired as optional secrets | `fnb-edge/k8s.yaml` `optional: true` |
| Live token exchange / cert acceptance | **not performed in readiness** (by design — activation is a separate gated step) | `services/fnb-agent-node/readiness.py` |
| Bank-controlled callback origin authenticated | `fnb-bank-node` HMAC over raw body | `services/fnb-bank-node/app.py` |
| Bank-granted delegated authority recorded | KSSCP delegation records | `KoreQuantumHandshake` mandate/delegation checks |

The design is **deliberately read-only at readiness**: `fnb-agent-node`'s
readiness ladder is evidence-derived and refuses to claim production readiness
without the full prefix of checks (`CREDENTIAL_PENDING → ENDPOINT_PENDING →
NETWORK_BLOCKED → AUTH_PENDING → BANK_AGENT_REACHABLE → VAULT_READY →
LEDGER_READY → SERVICEBUS_READY → SYNC_READY → PRODUCTION_READY`). This is the
strongest honest-readiness implementation in the codebase — but it means
`PRODUCTION_READY` cannot be inferred from an internal handshake alone; a live
credential-bound exchange is still required and is currently `UNVERIFIED`.

## 4. Can the vault handshake be reused for bank connectivity?

**Not directly.** The KSSCP handshake is a *policy validation over provisioned
records*, not a wire handshake a bank can answer. Reusing it for bank
connectivity would require the bank to accept/present the same
artefacts (trust anchor, mandate, delegation, pairing cert) — that is an
onboarding/integration step the bank must participate in, not something a
KoreNet component can self-complete.

What **is** reusable:

- The **pairing manifest** model (identity + scope) as the artefact a bank signs.
- The **delegation ∩ requested** authorisation pattern for scoping what a bank
  grants.
- The **fail-closed, first-failing-stage** pipeline shape from `BankNodeBootstrap`.

What must **not** be reused:

- `QuantumHandshake.Module` (fake crypto).
- The KIP `HANDSHAKE` phase (no external call).
- The UV-LICK script output (self-attested).

## 5. Gap: no component performs a live external bank handshake today

The only real bank-facing transport is `fnb-edge` (mTLS/OAuth to
`api.p.fnb.co.za`), and it is credential-gated with credentials unverified.
Every other "handshake" is internal. Therefore:

- **Internal trust:** established (KSSCP) where the bootstrap runs — invocation
  coverage `UNVERIFIED`.
- **External/bank trust:** only via `fnb-edge` credentials — `UNVERIFIED` whether
  provisioned or accepted.
- **The KIP "handshake":** synthetic — must not be cited as bank trust.
