# ASF Security Architecture

The Autonomous Software Factory is a **read-only / propose-only** software
delivery-intelligence service. Its security posture is defence-in-depth and
fail-closed.

## Threat model (STRIDE summary)

| Threat | Mitigation |
|---|---|
| **Spoofing** | Inbound RS256 JWT verification (issuer/audience/exp/iat required) when `ASF_AUTH_ENFORCE=true`. mTLS at the ingress (client cert required, depth 2). |
| **Tampering** | Every authoritative output is LICK HMAC-SHA256 signed over the canonical JSON payload; Fabric mirroring verifies the signature before promotion. |
| **Repudiation** | correlationId on every request/log/event; append-only `asf.factory_report` audit table; all outputs signed. |
| **Information disclosure** | No PII (opaque PR/author handles). Secrets only from Key Vault via Workload Identity + CSI driver. TLS 1.3 in transit. |
| **Denial of service** | HPA (2–6 replicas), PDB (minAvailable 1), resource limits, 4 MB request body cap, upstream timeout. |
| **Elevation of privilege** | Non-root container, `readOnlyRootFilesystem`, all Linux capabilities dropped, `allowPrivilegeEscalation: false`, seccomp `RuntimeDefault`. Least-privilege UAMI (AcrPull, SB Sender/Receiver, KV Secrets User only). |

## Fail-closed behaviours

- **LICK key missing** → `LICK_KEY_NOT_PROVISIONED` (HTTP 503); no unsigned
  authoritative output is ever emitted (`NO_SIGNATURE_NO_TRUST`).
- **JWT enforced but key missing** → `JWT_KEY_NOT_PROVISIONED` (HTTP 503).
- **Upstream not configured** → `UPSTREAM_NOT_CONFIGURED` (HTTP 503); ASF refuses
  to fabricate a delivery view rather than returning hollow metrics.
- **Any caught error** → structured JSON log + publish to
  `korenet-infrastructure-errors` with correlationId + severity
  (`NO_SILENT_FAILURES`).

## Propose-only guarantee

ASF has no execution surface. It cannot merge a PR, dispatch a workflow, or
deploy. Its only "actions" are `RunbookProposal` objects carrying the exact
confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`):

| Runbook | Meaning |
|---|---|
| `RB-PIPELINE-RETRY-001` | Propose re-running a failing pipeline with flaky failures. |
| `RB-PR-BLOCK-001` | Propose a merge hold on a CRITICAL-risk PR. |
| `RB-DEPLOY-PROMOTE-001` | Propose promoting a ready environment. |
| `RB-ROLLBACK-RECOMMEND-001` | Propose rolling back a failed deployment. |

The runbook executor independently enforces the confirmation phrase **and** the
PNR preflight gate (armed-state + kill-switch) before any state change.

## Secrets

| Secret | Source | Purpose |
|---|---|---|
| `ASF_LICK_KEY` | Key Vault `asf-lick-key` | LICK signing |
| `KORENET_JWT_SECRET` | Key Vault `korenet-jwt-secret` | Upstream service JWT minting |
| `KORENET_JWT_PUBLIC_KEY` | Key Vault `korenet-jwt-public-key` | Inbound JWT verification |
| `KORENET_PG_CONNECTION_STRING` | Key Vault `korenet-pg-connection-string` | Audit persistence |

The dev LICK key is only enabled when `ASF_LICK_ALLOW_DEV_KEY=true` (never in
production).
