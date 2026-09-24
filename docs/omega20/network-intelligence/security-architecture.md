# NET Security Architecture

Network Path Intelligence (`omega20-network-intelligence`) is a **read-only /
propose-only** network-path intelligence service. Its security posture is
defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `NET_AUTH_ENFORCE=true`; issuer `https://auth.korenet.cloud`, audience `korenet-fleet`. mTLS at the ingress (client cert required). |
| **Tampering** | Every authoritative output (`NetworkReport`, `/paths`, `/drift`) is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `network.network_report` audit table; all outputs signed. |
| **Information disclosure** | No PII and no packet payloads — inputs are opaque path descriptors (`source->dest:port`), NSG rule names, and route/next-hop names only. Secrets sourced from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | Request body cap, upstream timeout (`NET_UPSTREAM_TIMEOUT_SECONDS`), container resource limits. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Authentication & identity

- **Inbound (`JwtVerifier`)** — RS256 Bearer JWT (PyJWT). When
  `NET_AUTH_ENFORCE=true`, `exp`, `iat`, `iss`, and `aud` are all required and the
  token is verified against `KORENET_JWT_PUBLIC_KEY`. When enforcement is off,
  claims are read unverified (`verified: false`) for observability only.
- **Outbound to upstream (`UpstreamClient`)** — a short-lived (300s) HS256 JWT is
  minted from `KORENET_JWT_SECRET` (issuer `korenet.cloud`, audience
  `api.korenet.cloud`, subject `omega20-network-intelligence`), or a static
  `NET_METRICS_API_BEARER` when provided.
- **Signing (`LickSigner`)** — per-service LICK HMAC-SHA256 over the canonical
  `timestamp.nonce.payload` message; key id `net-lick-primary`
  (`net-lick-dev` only when the gated dev key is used).

## Deterministic-comparison guarantee

Latency quantities are integer milliseconds end-to-end (`latencyP95Ms`,
`latencySlaMs`). A path breaches when `latencyP95Ms > latencySlaMs` and fails
when it exceeds `latencySlaMs x NET_LATENCY_FAIL_MULTIPLIER` — an exact integer
comparison with no silent rounding. Reachability, egress-exposure,
unexpected-allow, and drift decisions are boolean and deterministic.

## Fail-closed behaviours

- **LICK key missing** -> `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but no token** -> `JWT_MISSING` (HTTP 401).
- **JWT invalid / expired** -> `JWT_INVALID` (HTTP 401).
- **JWT enforced but no verify key** -> `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** -> `UPSTREAM_NOT_CONFIGURED` (HTTP 503); NET refuses
  to fabricate a network view rather than returning a hollow topology.
- **Upstream non-2xx / unreachable** -> `UPSTREAM_HTTP_ERROR` /
  `UPSTREAM_UNREACHABLE` (HTTP 502).
- **Any caught error** -> structured JSON log + publish to
  `korenet-infrastructure-errors` (category `infrastructure`) with correlationId +
  severity (`NO_SILENT_FAILURES`).

## Propose-only guarantee

NET has no execution surface. It cannot open a path, block egress, edit an NSG
rule, or change a route. Its only "actions" are `RunbookProposal` objects
carrying the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Trigger | Meaning |
|---|---|---|
| `RB-NET-OPEN-REQUIRED-PATH-001` | `blockedRequired` | Propose opening a required-but-blocked path (reachability gap). |
| `RB-NET-BLOCK-EGRESS-001` | `egressExposed` | Propose blocking allowed public egress that is not allowlisted. |
| `RB-NET-TIGHTEN-NSG-001` | `unexpectedAllow` / NSG drift | Propose reverting an over-permissive NSG rule to baseline. |
| `RB-NET-FIX-ROUTE-001` | Route (UDR) drift | Propose restoring a drifted route next hop to baseline. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change; nothing is agent-liftable.

## Data classification

| Data | Class | Handling |
|---|---|---|
| Path descriptors (`source`, `dest`, `port`, `protocol`) | Internal topology metadata | No PII, no packet payload; opaque identifiers only. |
| NSG rules (`name`, `access`, `baselineAccess`) | Internal security-control metadata | Rule names + allow/deny state only. |
| Routes (`name`, `nextHop`, `baselineNextHop`) | Internal routing metadata | Next-hop identifiers only. |
| `NetworkReport` (paths, `nsgDrift`, `routeDrift`, proposals) | Signed authoritative output | LICK-signed; append-only audit in `network.network_report`. |

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `NET_LICK_KEY` | Key Vault `net-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting (HS256) |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound RS256 JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `NET_LICK_ALLOW_DEV_KEY=true` (never in
production).