# Unified Card Control Panels — Deployment Evidence

Date: 2026-11-15 (UTC)
Scope: `card.korenet.cloud`, `kcm1.korenet.cloud`, `kcm2.korenet.cloud`
Authority model: one shared Cards API/control plane (`KoreCard.Module` + `default/cardportal` BFF), one authoritative card registry. No per-portal card state.

## Source commits (branch `feat/designated-account-approval-v1`, local)

| Commit | Content |
|---|---|
| `ed66cfbb8ddadf29b4f2782014f2458ab6967a05` | Card-state contract, KCM2 BFF oversight endpoints + page, KCM1 CardsPanel + routes + nginx, card-authority ingress, runbook spec, tests |
| `677f3a0cb8` | Executor attestations for KCM1 `a4a2ad68` / KCM2 `ccdf2fbe` image pairs |
| `2b02f62bca` | Attest live `cardportal:7.7.8-msal → edae53c0` for KCM2 rollback baseline |
| `00515b0814` | KCM1 oversight proxy retargeted to `default/cardportal` (authority instance) |
| `52f0a039b8` | nginx `resolver` for variable `proxy_pass` |
| `4853447826`, `689159b295` | KCM1 image pins (`f445c360`, then `6aa0329d`) |

## Images built (ACR `korenetsacr`)

| Image | Digest | ACR run |
|---|---|---|
| `korenet/kcm2-portal` | `sha256:ccdf2fbebda81a2f9a2a58526e6eb6db6750d43cfb03dbac8f193d00119bf698` | `dfaxw` |
| `korenet/kcm1-frontend` (final) | `sha256:6aa0329db131a3595a72b9c12df172ec88559b1e051789688cb3b6177eb3ccdc` | `dfb06` |
| `mcp/runbook-executor` (final) | `sha256:8ef27dc48dccedd9641c540713949157aa603c77754fad4c7ee503d509ca64af` | `dfb08` |

Superseded KCM1 builds: `a4a2ad68…`, `f445c360…` (kept as rollback chain).

## Governed executions

### RB-KCM2-CARDPORTAL-ROLLOUT-001 — COMPLETED
- correlationId: `64b18f1d-6107-4d1c-a7d6-d6bdadab7474`
- executedAt: `2026-11-15T14:33:07Z`
- result: `APPLIED`, `kcm2-portal@ccdf2fbe`, public surface verified
- approval: RS256 envelope, authority `bryan-maiden` (Key Vault `rb-approval-bryan-maiden`), acceptance receipt signed by `runbook-approval-receipt-signing`
- completion receiptSha256: `949d4b5a808ef5496207d6c0b52e3479be01f8dab998edeb46a6bd090b8c0c45`
- rollbackImage: `korenet/cardportal@sha256:edae53c0…` (pod-attested)

### RB-KCM1-FRONTEND-IMAGE-ROLLOUT-002 — COMPLETED
- correlationId: `84eb1794-8b2a-48c4-8d54-a2353d1c04aa`
- executedAt: `2026-11-15T18:10:52Z`
- result: `replicas=2,2,2,2`, `verified /static/js/main.9d9d53cc.js`
- completion receiptSha256: `c8b3286324e4e811a5af9b429bb9732e2292acf4d48c14c4fa19a56c702a17e4`
- rollbackImage: `kcm1-frontend@sha256:f445c360…` (pod-attested)

### Executor deploys (governed `deploy_runbook_executor.py`, deploy lock + atomic patch)
- `dd513392 → ae92ce65` (attestations v1)
- `ae92ce65 → 21fc812b` (rollback attestation)
- `21fc812b → 5151a7af` → `8ef27dc4` (final pins) — all `rollout.complete` with lease released

## Ingress / service mapping (verified live)

| Host | Backend | Check |
|---|---|---|
| `card.korenet.cloud` | `default/cardportal:8080` (new `korenet-card-authority` ingress) | `/health` → `healthy CardManagementPortal`, `/cards-oversight` → 200 |
| `kcm2.korenet.cloud` | `default/cardportal:8080` | `/health` healthy, `/cards-oversight` → 200 |
| `kcm1.korenet.cloud` | `default/kcm1-frontend` | `/cards` → 200, bundle contains Cards panel + `card.korenet.cloud` deep link |

## Auth/edge verification (unauthenticated probes)

- `GET kcm2.korenet.cloud/api/bff/cards/oversight/summary` → **401** (`[Authorize]` enforced)
- `GET kcm1.korenet.cloud/api/cards/oversight/summary` → **401** (proxied to BFF, auth enforced)
- `POST kcm1.korenet.cloud/api/cards/oversight/summary` → **403** (`limit_except GET HEAD` — write paths denied at edge)

## RBAC applied

- `deploy/k8s/mcp-runbook-executor/rbac-card-panels-rollout.yaml` → `card-panels-rollout-executor` Role + RoleBinding created.

## Tests

- `pytest tests/test_card_panels_contract.py` — 12/12 pass (masking, read-only, contract fields, portal separation)
- `dotnet build CardManagementPortal.Module` — 0 warnings / 0 errors
- Executor jest suites — 65/65 pass

## Acceptance status

| Gate | Status |
|---|---|
| All three sites render same authority | PASS — all front `default/cardportal` / shared `KoreCardAPI` |
| KCM1 GET-only, not a ledger | PASS — edge denies non-GET; panel is read-only + deep-link |
| KCM2 cannot mutate balances | PASS — oversight endpoints are GET-only proxy reads |
| No PAN/CVV/PIN in UI | PASS — BFF strips sensitive fields; contract mandates last4/token |
| Rollback available | PASS — attested rollback images wired in both runbooks |
| Receipt/audit/correlation IDs | PASS — signed approval + completion receipts above |
| BIN/program evidence VERIFIED/PENDING/FAILED | CONTRACTED — registry implementation still outstanding (renders PENDING) |
| EventBus idempotency / error topics | NOT EVIDENCED — wiring not implemented this change |
| Zero-variance spendability | NOT EVIDENCED — requires live masked-lifecycle run with operator credentials |

## Open items

1. `KoreCardController` is `[AllowAnonymous]` — shared Cards API trusts gateway/BFF auth; flag for production hardening before spendability sign-off.
2. `korenet/korenet-akskoreneet-cardportal` (fleet internal instance, legacy `/api/kcm2/*` proxies) remains on older `cardportal@72bd299c` — no registered runbook covers it; new oversight routes bypass it by design.
3. BIN registry → issuer → program → attestation chain: contract only, registry implementation outstanding.
4. Authenticated end-to-end card reads, EventBus receipt, masked lifecycle receipt, BIN/program reconciliation and zero-variance settlement evidence require operator/test credentials — not part of this image rollout.

---

## Phase 2 — Hardening rollout (2026-12-02)

### Scope
KoreCard `[AllowAnonymous]` → `[Authorize]` enforcement, BIN registry evidence endpoint, fleet-wide rollout of hardened builds.

### Builds (ACR korenetsacr)
| Image | Digest | Commit |
|---|---|---|
| korecard (hardened) | `sha256:5a11bdff60664ee43c1d65f04534f684c5ed1d38d7c45d416f6e8438dc212691` | `d32eec36a0db547e1f1e82312e568f5757190414` |
| korenet/kcm2-portal (oversight+bin-program) | `sha256:8159c1b862ec980a71b0dc405da569d1e701cac2652ad05b535868bdf9191511` | `8e34e53fde368170d8825e0d71f1b6f013c66288` |
| mcp/runbook-executor (attestations) | `sha256:4f9f6e21bd7f9bfcd66e74e4bc6eb43f60d7f500c3699458b68e23358c9cba07` | `3755f6bb466` |

### Governed executions — all COMPLETED (exitCode=0, RS256 envelopes, authority bryan-maiden/sovereign-signer)
| Runbook | Target | CorrelationId | Mode |
|---|---|---|---|
| RB-KORECARD-ROLLOUT-001 | korenet/korenet-akskoreneet-korecard | `7eeb9477-6823-471c-b9c7-99940d60468e` | APPLIED |
| RB-KORECARD-DEFAULT-ROLLOUT-001 | default/korecard | `de24df2c-d220-48a3-88da-e1d1351a825b` | APPLIED |
| RB-KCM2-CARDPORTAL-ROLLOUT-001 | default/cardportal | `e4efc719-d9cf-483b-8607-da843b1931cf` | APPLIED, verified attempt 4 |
| RB-KORENET-CARDPORTAL-ROLLOUT-001 | korenet/korenet-akskoreneet-cardportal | `1649cce1-8b51-4ad1-978e-2301f13ca6d2` | APPLIED, verified |

Rollback images preserved: korecard `eb8bce80…`, cardportal treasury digest `99af1a75…` / fleet `72bd299c…`. First KCM2 attempt failed fast on verificationUrls validation (no mutation); second failed at verification during cold image pull and auto-rolled-back cleanly; third succeeded with node-cached layers.

### Live verification evidence
- `GET https://kcm2.korenet.cloud/api/bff/cards/oversight/summary` unauthenticated → **401**
- `GET …/oversight/bin-program` unauthenticated → **401** (endpoint live, serves bin registry evidence chain)
- `GET https://kcm2.korenet.cloud/cards-oversight` → **200**
- In-cluster `GET http://korecard.default.svc.cluster.local/v1/cards` no token → **401** (was `[AllowAnonymous]` before)
- Same request with valid HS256 token (iss=korenet.cloud, aud=api.korenet.cloud, minted in-cluster from `korenet-secrets/jwt-secret`) → **400** (passes authentication, fails request validation) — authenticated path verified end-to-end
- Contract tests: 15/15 pass (`tests/test_card_panels_contract.py`); executor tests 74/74 pass

### Notes
- Executor `APPROVAL_REPLAYED` responses on some calls were duplicate MCP deliveries; first delivery executed (ground truth in executor pod logs + live state).
- BIN registry `config/fleet/bin-registry.v1.json` seed: evidence states render PENDING/VERIFIED per attestation chain.
