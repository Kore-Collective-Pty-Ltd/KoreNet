# 23 — SECURITY GAPS

Authorization, secrets, key management, PKI, zero trust and post-quantum

**Generated:** 2026-09-05T22:02:58Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Posture summary

| Control | State |
|---|---|
| Authorization boundary | **BROKEN AT SCALE** — 79 class-level `[AllowAnonymous]` controllers (G-P0-001) |
| Secret storage | **BROKEN** — signing secret plaintext in 15 pod specs (G-P0-002) |
| Secret audit | **ABSENT** — no Key Vault diagnostic settings on any of 21 vaults (G-P0-012) |
| Certificate issuance | **IMPOSSIBLE** — no reachable issuing CA (G-P0-011) |
| Certificate revocation | **IMPOSSIBLE** — same cause |
| Credential hygiene | **COMPROMISED** — keys in pushed history, unrotated (G-P0-015) |
| Identity segregation | **BROKEN** — a shared auth identity holds vault-scope write (G-P1-017) |
| mTLS enforcement | PARTIAL — 39 ingresses genuinely enforce `auth-tls-verify-client: on` |
| Zero trust | UNOWNED FAMILY — 891 source mentions, no owning component |
| Post-quantum | DECLARED — quantum-sovereign posture declared in the mesh topology; no PQC primitive located in the signing path |

## The PKI finding, stated precisely

`CN=KoreNet SuperAdmin Universal CA` and `CN=KoreNet mTLS CA G2` exist **only as public
certificates** in the `korenet-client-mtls` trust bundles. Their private keys are held offline or
lost. Checked and absent from: Key Vault (only three certificate objects exist, and the
superadmin one is a leaf with no `keyCertSign`), Kubernetes (the stored client key is a leaf key,
not the CA key), cert-manager (zero issuers have `spec.ca`), the working tree, and git history.

**Nobody can issue or revoke a KoreNet mTLS certificate today.** Revocation being impossible is
the more serious half.

A replacement `korenet-mtls-ca-g3` has been created and is Ready with "Signing CA verified", and
a certificate has been issued from it and verified to chain. The remaining step was deliberately
not taken: appending G3 to `korenet-client-mtls` is technically safe and additive, but it grants
any G3-issued certificate access to **all 39 mTLS ingresses at once**. That is an authority
grant, not a technical step.

Recovery of the original CA is categorically impossible — the trust bundle pins the CA's public
key, and only the original private key can produce chaining certificates. No HSM or signing
service can substitute; a different key is simply a different CA.

## Two risk downgrades, recorded because they are honest

**The leaked superadmin certificates grant no access.** All five personal certs recovered from
git history are self-signed, expire 2035, and chain to nothing in the live bundle. They came from
an older superseded generator using `New-SelfSignedCertificate`. Rotation is hygiene, not an
active incident. Bryan's genuine live certificate is a different, CA-issued credential entirely.

**The CA private key was never committed.** Only leaf key/pfx pairs are in history. The CA itself
is intact — merely unreachable.

## Recommended architecture

Two-tier. A root in Key Vault Premium or a Managed HSM, non-exportable, used once offline to sign
an intermediate with a 10-20 year life. The intermediate becomes the cert-manager `ca` issuer
doing all day-to-day issuance and renewal for the 39 services. Losing the intermediate then
becomes recoverable — the property that is missing today. Trust bundles should carry the **root**
so that re-parenting the intermediate needs no bundle swap.

Note that `mhsm-staging` has been stuck in `PartiallyDeleted` since 2025-10-21 and its hostname
does not resolve, and that Azure Trusted Signing signs artifacts, not certificates — it cannot
host a CA key.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-014 — Tenant welcome packs with credentials were downloadable without authentication | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces | **P0** | PARTIAL | 1 | REPAIR | ENGINEERING |
| G-P0-002 — Production JWT signing secret carried as plaintext env on live workloads | **P0** | OPEN | 1 | REPAIR | OPERATOR |
| G-P0-011 — No reachable issuing CA — the SuperAdmin Universal CA private key is not in the estate | **P0** | PARTIAL | 1 | EXTEND | HUMAN |
| G-P0-012 — Key Vault audit logging absent on all 21 vaults | **P0** | OPEN | 1 | CREATE | OPERATOR |
| G-P0-013 — Leaked ops token still live under three unrotated key names | **P0** | OPEN | 1 | REPAIR | OPERATOR |
| G-P0-015 — Committed private keys and credential material remain compromised in pushed history | **P0** | PARTIAL | 1 | REPAIR | HUMAN |
| G-P1-017 — Kubernetes secret projection rides an over-privileged shared identity | **P1** | OPEN | 1 | REPAIR | OPERATOR |
| G-P1-010 — HSM signing path is provisioned as IaC but never applied or wired | **P1** | OPEN | 3 | EXTEND | OPERATOR |
| G-P2-001 — 17 families have no owning component directory | **P2** | OPEN | 3 | REFACTOR | ENGINEERING |
| G-P2-008 — Continuous drift detection (architecture, security, data, operations) does not exist | **P2** | OPEN | 6 | CREATE | ENGINEERING |

## Detail

### G-P0-014 — Tenant welcome packs with credentials were downloadable without authentication

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F94 ADMINISTRATION, F70 SECURITY, F88 INSTITUTIONAL PARTNERS |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | HUMAN |

**Claim.** GET /packs/{tenant_id}/download had no auth check and served a ZIP containing client_id, client_secret, an HS256 JWT secret, a minted bearer and a PFX passphrase. Log Analytics shows 74 successful downloads from 73 distinct external IPs in a 7-day window across 10 tenants including a live partner and a central bank. A session-scoped fix exists locally; it is not deployed.

**Evidence.**

- Recorded finding: portal-packs-unauth-credential-exposure (2026-08-11)
- `korenet_portal/app/main.py`
- The referenced exposure evidence directory is NOT present in this working tree — `evidence/` exists but contains no pack-download-exposure folder. The Log Analytics query is the reproducible source; the exported evidence must be re-located or re-exported before it can be relied on for the counterparty notification.

**Impact.** A leaked pack grants a full portal session as that tenant, reaching vault pairing, NCD issuance, settlements and secret rotation. An attacker could rotate the tenant's own secrets.

**Remediation risk.** require_tenant is insufficient: current_tenant() falls back to the Host header, so a visitor to a tenant subdomain resolves as that tenant. Credential endpoints must check the session directly.

**Done when.**

- Anonymous download returns 404 (not 403, to prevent enumeration)
- All 151 pack credential sets rotated, not only the 10 confirmed downloaded
- Affected counterparties notified through the legal/compliance path

### G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F02 KORENET, F11 KOREAUTH, F59 BANK INTEGRATION, F70 SECURITY, F90 API / SDK |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** 79 of 471 controller files in KoreNet.API/Controllers carry a class-level [AllowAnonymous]; 1,679 [AllowAnonymous] occurrences exist across 397 controller files. Settlement reporting and Investec payment/auth endpoints were individually fixed; the class of defect was not.

**Evidence.**

- KoreNet.API/Controllers/ (471 files; measured 2026-09-05 by Scripts/omega_gap_matrix/verify_p0_claims.py)
- KoreNet.API/Controllers/ApiCompatibilityController.cs, ApoController.cs, BankConnectorController.cs, BankOfAmericaController.cs, BankProxyController.cs, BofaTreasuryJournalStubController.cs, BondPortalController.cs, CoreLedgerDepositController.cs (class-level, sampled)
- KoreNet.API/Controllers/SettlementReportingController.cs — previously anonymous, now [Authorize]
- KoreNet.API/Controllers/InvestecOpenBankingController.cs — /auth + /payments previously anonymous

**Impact.** An unauthenticated caller reaching a bank-connector or ledger-deposit surface is an uncontrolled financial execution path. The same shape already produced a chained anonymous-auth -> anonymous-payment defect on the Investec controller.

**Remediation risk.** Blanket authorization changes can break out-of-repo consumers. Requires per-controller posture decision, not a mechanical sweep.

**Done when.**

- Automated test asserting zero class-level [AllowAnonymous] outside an explicit reviewed allow-list
- Per-controller posture record (public-by-design vs must-authenticate) committed to the repo
- Live probe of each formerly anonymous route returning 401 without credentials

### G-P0-002 — Production JWT signing secret carried as plaintext env on live workloads

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F11 KOREAUTH, F70 SECURITY, F72 KEY MANAGEMENT |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | OPERATOR |

**Claim.** A single JWT signing literal is exposed as a plaintext env value on 15 workloads and duplicated across 36 Secret keys in 10+ namespaces. Reading a pod spec is sufficient to mint valid tokens for the production API.

**Evidence.**

- Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (measured 2026-08-14)
- default/korenet-api carries KORENET_JWT_SECRET as plaintext env AND via korenet-secrets refs
- korenet_infrastructure/api/app.py — KORENET_JWT_SECRET is the signing var

**Impact.** Authentication bypass for the production API. Secret-store indirection provides no protection while the same value is in the pod spec.

**Remediation risk.** Rotation invalidates all live sessions across 15 workloads and 36 secret keys; must be a planned, gated, coordinated operation, not an ad-hoc secret update.

**Done when.**

- Zero plaintext signing-secret env values in any workload spec (and in the manifests that produce them)
- Single Key Vault-backed source with Workload Identity projection
- Old token rejected / new token accepted, verified by an operator

### G-P0-011 — No reachable issuing CA — the SuperAdmin Universal CA private key is not in the estate

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F72 KEY MANAGEMENT, F70 SECURITY, F75 ZERO TRUST, F73 HSM |
| Brownfield mode | EXTEND |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** The CA private key for CN=KoreNet SuperAdmin Universal CA is absent from Key Vault, Kubernetes, cert-manager (no issuer has spec.ca), the working tree and git history. A replacement G3 CA was created and is Ready, but no ingress trusts it: G3 is not in the korenet-client-mtls bundle.

**Evidence.**

- Recorded finding: korenet-pki-no-reachable-issuing-ca (measured 2026-08-02)
- Infrastructure/k8s/pki/ — G3 bootstrap + CA clusterissuer, applied and Ready
- 39 ingresses enforce auth-tls-verify-client:on against korenet-client-mtls

**Impact.** No KoreNet mTLS certificate can be issued or revoked today. Revocation being impossible is the more serious half of this.

**Remediation risk.** Appending G3 to the trust bundle grants any G3-issued certificate access to all 39 mTLS ingresses simultaneously — an authority grant, not a technical step.

**Done when.**

- Two-tier root/intermediate with the root non-exportable in KV Premium or a Managed HSM
- Documented, exercised revocation path
- Trust bundle carries the root so re-parenting the intermediate needs no bundle swap

### G-P0-012 — Key Vault audit logging absent on all 21 vaults

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F95 REPORTING, F13 KORECOMPLIANCE |
| Brownfield mode | CREATE |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** az monitor diagnostic-settings list returns [] for all 21 Key Vaults in the subscription, including koreconfigsa (746 secrets, bank credentials) and the six per-bank edge vaults. 55 Log Analytics workspaces exist; nothing was ever wired to them.

**Evidence.**

- Recorded finding: keyvault-audit-logging-absent (measured 2026-08-02)

**Impact.** The question 'which principal read this bank credential, and when' cannot be answered. Data-plane secret reads are not in the Activity Log. This blocks any evidence-based decision to narrow a vault role assignment and contradicts the estate's own auditability doctrine.

**Remediation risk.** Log ingestion cost across 21 vaults should be sized before enabling.

**Done when.**

- AuditEvent diagnostic setting present on every vault, declared as IaC in-repo
- A test secret read appears in the workspace

### G-P0-013 — Leaked ops token still live under three unrotated key names

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** The 64-char ops token that SENTINEL_BEARER was rotated away from was reused verbatim for JWT_BEARER (korenet-copilot), PnrEmergencyPayroll__ApiBearer (x3) and CRM_API_KEY (x2). SENTINEL_BEARER itself was rotated; the siblings were not.

**Evidence.**

- Recorded finding: pnr-ops-auth-leaked-token-shared-keys (verified by hash comparison 2026-08-02)
- _run_sovereign_stack.py — source literal scrubbed; value remains in git history

**Impact.** The compromised token remains valid on the PNR/Sentinel ops auth path. Rotating one key name did not scrub the value.

**Remediation risk.** korenet-copilot/pnr-ops-auth[JWT_BEARER] must become a valid PNR JWT, not another opaque token, or the executor bootstrap rollout stays 401.

**Done when.**

- No two logical secrets share a value (hash comparison, values never printed)
- Old token rejected on the PNR endpoint

### G-P0-015 — Committed private keys and credential material remain compromised in pushed history

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F70 SECURITY, F72 KEY MANAGEMENT |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | G-P0-011 |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** 35 private keys (.key/.pfx/.p12) plus 9 .pem keys were committed and pushed. They have been untracked and .gitignore corrected, but untracking is not history removal and rotation has not been performed. A .b64 wrapper (shaun.pfx.b64) bypasses every key-material ignore pattern.

**Evidence.**

- Recorded finding: private-keys-committed-rotation-required
- korenet_portal/packs_meta/*/CREDENTIALS.txt — client_secret + HS256 JWT secret committed
- Detector: git ls-files '*.b64'

**Impact.** Every committed key is compromised regardless of the untracking. Mitigating factor: the five leaked superadmin certs are self-signed and chain to nothing in the live trust bundle, so they grant no mTLS access today.

**Remediation risk.** History purge rewrites a shared branch and breaks every clone; force-push is human-coordinated only.

**Done when.**

- Every key rotated and reissued as a Key Vault secret surfaced via Workload Identity
- *.b64 added to .gitignore; git ls-files '*.b64' returns nothing sensitive
- BTC mainnet WIF assessed for funds, swept if funded, then rotated

### G-P1-017 — Kubernetes secret projection rides an over-privileged shared identity

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F11 KOREAUTH |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | G-P0-012 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | OPERATOR |

**Claim.** The app registration named 'KoreNet Email Service' holds Key Vault Secrets User AND Secrets Officer (write) at vault scope on koreconfigsa (746 secrets, including bank credentials). It has seven client secrets and is referenced by 23 deployments. It has no identified Key Vault consumer, but its Key Vault grants remain.

**Evidence.**

- Recorded finding: standard-bank-rails-credential-state, 'Vault-access blast radius' (2026-08-02)

**Impact.** A shared authentication identity carries write access to the platform secret store. Because Key Vault audit logging is absent (G-P0-012), it cannot be proven whether it has ever been used.

**Remediation risk.** Narrow ONLY the Key Vault role assignments. Never disable the app registration or rotate its secrets — it is heavily shared for Graph/OIDC authentication.

**Done when.**

- Dedicated per-purpose identities with secret-scoped grants
- Vault-scope Secrets Officer held by no shared authentication identity

### G-P1-010 — HSM signing path is provisioned as IaC but never applied or wired

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F73 HSM, F72 KEY MANAGEMENT |
| Brownfield mode | EXTEND |
| Wave | 3 |
| Blocked by | G-P0-011 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | OPERATOR |

**Claim.** Infrastructure/bicep/hsm-signing/ provisions an HSM-backed key with least-privilege RBAC and has been merged, but nothing applies bicep in CI. No live application bootstrap calls wire_azure_kv_signing. The ITT signing-gateway chart is a skeleton that cannot render: it is missing _helpers.tpl, service, ingress, secret and serviceaccount templates, and has no image in ACR.

**Evidence.**

- korenet_infrastructure/sovereign_crypto_core/hsm_backend.py — the legitimate digest-in/sig-out path
- Recorded finding: hsm-signing-gateway-not-deployable (2026-07-16)

**Impact.** LICK verification remains HMAC-SHA256 with a shared symmetric key. Asymmetric signing exists as an unexercised primitive.

**Remediation risk.** The signing principal is a shared app registration named 'KoreNet Email Service'; it must be segregated to a dedicated identity before it is granted crypto rights.

**Done when.**

- Signing key non-exportable and used via digest-in/sig-out only
- Dedicated signing identity, not a shared app registration
- Dual-verify rollout completed before any sign-side flip

### G-P2-001 — 17 families have no owning component directory

| | |
|---|---|
| Severity | **P2** |
| State | OPEN |
| Families | F16 KOREREPOSITORY, F17 KOREDEPOSITORY, F22 DQS, F28 KOREUP, F29 GETBACK, F30 KORE TAXI, F40 LEGACY-MONETARY TRANSITION, F43 BURN / RETIREMENT, F45 PRIVATE MARKETS, F49 ARBITRAGE, F53 LEDGER HYDRATION, F54 LEDGER MERGE, F57 UETR, F68 ASSET REGISTRY, F73 HSM, F75 ZERO TRUST, F97 LICENSING / AUTHORITY REGISTRY |
| Brownfield mode | REFACTOR |
| Wave | 3 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** These families are referenced by source code but no component directory owns them. The capability probe found source-file mentions for every one of them, so none is absent — each is un-owned. UETR (4,047 mentions), LICENSING (2,511), LEDGER HYDRATION (1,625) and ASSET REGISTRY (1,471) are substantial capabilities with no home.

**Evidence.**

- Scripts/omega_gap_matrix/capability_probe.json (generated 2026-09-05, 21,729 source files scanned)
- Scripts/omega_gap_matrix/discovery.json — componentCount=0 for each of the 17

**Impact.** Un-owned capability cannot be versioned, tested, deployed or held to an SLA independently. This is why UETR handling is spread across six divergent stores.

**Remediation risk.** Extracting a component from embedded code can create the duplicate it was meant to remove.

**Done when.**

- Each of the 17 has either an owning component or a recorded decision that it stays embedded

### G-P2-008 — Continuous drift detection (architecture, security, data, operations) does not exist

| | |
|---|---|
| Severity | **P2** |
| State | OPEN |
| Families | F76 OBSERVABILITY, F70 SECURITY, F91 DATA PLATFORM, F77 SRE |
| Brownfield mode | CREATE |
| Wave | 6 |
| Blocked by | G-P1-011 |
| Tier cap while open | TIER 12 OMEGA ULTRA PRIME INFINITY++ |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** No automated architecture-drift, security-drift, data-drift or operational-drift detector was located. Drift is currently found by ad-hoc investigation.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json — no owning component for drift detection
- Precedents that could be generalised: _scan_health_spoof.py, Scripts/audit_fabricated_write_endpoints.py, docs/runbooks/tools/golive_readiness_check.py

**Impact.** OMEGA ULTRA PRIME INFINITY+++ requires all four. Every drift finding in this assessment was discovered manually, which does not scale.

**Remediation risk.** A detector with a wrong baseline creates false confidence — the same failure mode as the health spoof.

**Done when.**

- Each detector runs on a schedule, emits evidence, and has a baseline that only shrinks
- Each detector validated against a known planted true positive before being trusted
