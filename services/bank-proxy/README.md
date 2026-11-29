# bank-proxy

The black-box absorption layer for external bank/rail integrations.

**Architecture (owner doctrine):** anyone with rails or a tenant exposes one of
their APIs to us; the integration is absorbed into this black box and exposed
internally as a uniform endpoint. Bank integrations under universal settlement
and ISO 20022 work the same way — one canonical model inside, per-channel
adapters at the edge.

**Non-negotiable properties:**

1. **Fails closed.** An endpoint with nothing behind it returns 503
   `CHANNEL_NOT_PROVISIONED` naming exactly what is missing. It NEVER
   synthesizes a bank response. A refusal is always structurally
   distinguishable from a bank attestation (`fabricated: false`,
   `provenance: INTERNAL_OBSERVATION` on anything locally generated).
2. **Provenance is preserved.** `EXTERNAL_ATTESTED` only when a real adapter
   round-trip with the institution produced the response. Nothing upgrades
   provenance.
3. **Byte-exact inbound auth.** HMAC-SHA256 over the raw request body exactly
   as received — no re-serialisation — per-desk secrets from Key Vault. Same
   discipline as the inward-confirmation-ingestor (owner directive).
4. **It does not decide anything.** Money-movement authorisation stays with
   the gated runbook executor; the proxy only carries already-authorised
   traffic.

## Endpoints

| Route | Purpose |
|---|---|
| `GET /health` | Liveness — this node's config only, never bank reachability |
| `GET /readyz` | Degraded-but-up; per-channel truth lives at `/channels/{bic}` |
| `GET /channels/{bic}` | Honest per-channel provisioning state |
| `POST /v1/submit/{bic}` | Carry an authorised instruction toward the institution's channel |
| `POST /v1/evidence/{bic}` | Ingest externally-sourced evidence (statements, receipts) with declared origin |

## Adapters

| Kind | Status |
|---|---|
| `dserver-iso20022` | ISO/SWIFT distribution endpoint — refuses until the far end verifiably answers |
| `statement-export` | Account-holder statement ingestion (csv/camt.053/mt940/ofx/pdf-text) — available now, read-only, zero bank cooperation |

Channel bindings via `PROXY_CHANNEL_BINDINGS` (`{"LISAZAJJ": "dserver-iso20022"}`).
Desk enrolment via `PROXY_DESK_SECRET_<DESK>` env projected from Key Vault.
