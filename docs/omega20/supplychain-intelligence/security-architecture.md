# SCI Security Architecture

Dependency & Supply-Chain Intelligence (SCI) is a **read-only / propose-only**
supply-chain intelligence service. It ingests a supply-chain snapshot
(components + SBOM baseline), scores per-component CVE exposure, license risk,
and provenance attestation, diffs the SBOM, and PROPOSES gated
patch/upgrade/replace/block runbooks. It patches, upgrades, replaces, and blocks
nothing. Its security posture is defence-in-depth and fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `SCI_AUTH_ENFORCE=true`; audience `korenet-fleet`, issuer `https://auth.korenet.cloud` by default. mTLS at the ingress (client cert required). |
| **Tampering** | Every authoritative output (report, `/components`, `/sbom-diff`) is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `supplychain.supplychain_report` audit table; all outputs LICK-signed. |
| **Information disclosure** | SBOM inputs are non-PII build metadata (component name, version, license id, attestation flag, CVE ids). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | Bounded replica set, PodDisruptionBudget (minAvailable 1), resource limits, request body cap, and `SCI_UPSTREAM_TIMEOUT_SECONDS` on the scan source. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender, KV Secrets User only). |

## Identity & authentication

Inbound requests to `/api/v1/supplychain/analyze`, `/report`, `/components`, and
`/sbom-diff` pass through the `require_auth` dependency, which extracts the
`Authorization: Bearer <token>` header and hands it to `JwtVerifier`:

- **`SCI_AUTH_ENFORCE=true`** — the token is decoded with **RS256** against
  `KORENET_JWT_PUBLIC_KEY`, requiring `exp`, `iat`, `iss`, `aud`, and validating
  `audience` (`SCI_AUTH_AUDIENCE`) and `issuer` (`SCI_AUTH_ISSUER`). Missing token
  → `JWT_MISSING` (401); missing verification key → `JWT_KEY_NOT_PROVISIONED`
  (503); any decode/validation failure → `JWT_INVALID` (401).
- **`SCI_AUTH_ENFORCE=false`** (default) — claims are read unverified for
  correlation only (`verified: false`); an absent/malformed token yields an
  anonymous principal. No authoritative output is ever emitted unsigned
  regardless of the auth mode.

Outbound calls to the read-only scan/SBOM source mint a KoreNet service JWT
(issuer `korenet.cloud`, audience `api.korenet.cloud`, subject
`omega20-supplychain-intelligence`) from `KORENET_JWT_SECRET`.

## LICK signing (NO_SIGNATURE_NO_TRUST)

`LickSigner` produces a per-service HMAC-SHA256 signature over the canonical JSON
(`sort_keys`, compact separators) of the payload, prefixed with a Unix timestamp
and a random nonce. The envelope carries `signature`, `timestamp`, `nonce`,
`keyId` (`sci-lick-primary`, or `sci-lick-dev` for the dev key), and
`algorithm: HMAC-SHA256`. The signing key comes from `SCI_LICK_KEY` (Key Vault);
the built-in dev key is only usable when `SCI_LICK_ALLOW_DEV_KEY=true` and is
never enabled in production. When no key is provisioned, signing raises
`LICK_KEY_NOT_PROVISIONED` (503) — SCI refuses to emit an unsigned authoritative
output.

## Exact-arithmetic guarantee

All risk scores use exact `decimal.Decimal` (Python) / `NUMERIC` (Postgres)
end-to-end — never IEEE-754 float. `riskScore` is serialized as a decimal string
across the API and events. No silent rounding.

## Risk scoring model (deterministic)

Per-component points total, capped at 100 (`risk.py`):

| Signal | Points |
|---|---|
| CVE per finding | CRITICAL 40, HIGH 20, MEDIUM 8, LOW 2 |
| Any CISA KEV present | +25 |
| License DENIED (`SCI_LICENSE_DENYLIST`) | +30 |
| License WARN (`SCI_LICENSE_WARNLIST`) | +10 |
| Missing attestation (when `SCI_REQUIRE_ATTESTATION=true`) | +15 |

`riskScore = min(100, sum)`. A component is **FAIL** when
`criticalCount > SCI_MAX_CRITICAL_CVES`, `highCount > SCI_MAX_HIGH_CVES`, license
is `DENIED`, a KEV is present, or attestation is required and absent; **WARN** on
license `WARN`, any medium CVE, or missing attestation; **OK** otherwise.

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (503).
- **JWT missing / invalid** → `JWT_MISSING` (401) / `JWT_INVALID` (401).
- **Scan source unset** → `UPSTREAM_NOT_CONFIGURED` (503) on `/report`; SCI
  refuses to fabricate a component view rather than returning hollow data.
  `/analyze` still works with a supplied snapshot.
- **Scan source unreachable / HTTP error** → `UPSTREAM_UNREACHABLE` (502) /
  `UPSTREAM_HTTP_ERROR` (502).
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`). `SecurityError` routes at severity HIGH,
  `UpstreamError` at severity MEDIUM.

## Propose-only guarantee

SCI has no execution surface. It cannot patch a CVE, upgrade a dependency,
replace a component, or block a build. Its only "actions" are `RunbookProposal`
objects carrying the exact confirmation phrase
(`CONFIRM RUNBOOK EXECUTION: <id>`) and `executionTool: runbooks_execute`:

| Runbook | Trigger |
|---|---|
| `RB-SCI-PATCH-CVE-001` | Fixable critical/high CVE (published fixed version). |
| `RB-SCI-UPGRADE-COMPONENT-001` | Component behind its SBOM baseline, or critical/high CVE with no published fix. |
| `RB-SCI-REPLACE-LICENSE-RISK-001` | Denied-license component. |
| `RB-SCI-BLOCK-UNATTESTED-001` | Missing provenance attestation (when required). |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate before any state change. Nothing is agent-liftable.

## Data classification

| Data | Classification | Handling |
|---|---|---|
| Component name / version / `direct` flag | Non-sensitive build metadata | Stored in the signed report; no PII. |
| License id | Non-sensitive metadata | Checked against deny/warn lists only. |
| CVE id / severity / `fixedVersion` / KEV flag | Public vulnerability data | Counted per severity; never a secret. |
| Provenance attestation flag | Non-sensitive metadata | Drives the unattested-component gate. |
| LICK signature envelope | Integrity material | Verified before Fabric promotion; not a secret. |

There is no cardholder data, no personal data, and no credential material in the
SCI report payload.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `SCI_LICK_KEY` | Key Vault `sci-lick-key` | LICK HMAC-SHA256 signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Outbound scan-source service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound RS256 JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Append-only audit persistence |

The dev LICK key is only enabled when `SCI_LICK_ALLOW_DEV_KEY=true` (never in
production).
