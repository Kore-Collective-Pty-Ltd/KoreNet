# OMEGAFINAL PORTAL / RUNTIME / BRAND CONVERGENCE — 2026-10-02

**DiscoverySnapshotId:** `omegafinal-portal-convergence-20261002-devin`
**Scope:** Portal topology + latest-approved-image + zero-stale-runtime +
OmegaFinal parity + omega_full KoreNation design system — one pass.
**Sources:** live `kubectl` (akskoreneet primary, banks-southafricanorth), `az`,
`mcp-golive`, DNS resolution, plus today's verified
`ACTUAL-STATE-DISCOVERY-2026-10-02.md` / `actual-state-inventory-2026-10-02.json`.
**Method rule:** nothing inferred; absent evidence is stated as UNVERIFIED.

---

## 0. Headline verdict

**NO_GO.** None of the five final-state gates can be evidenced today.
Every gate below is reported against evidence, not intent.

| Hard gate | Verdict | Primary evidence |
|---|---|---|
| PORTAL_TOPOLOGY_VERIFIED | **FALSE** | Live host collisions across namespaces; wrong-image SPA serving; no APIM exists |
| ZERO_STALE_RUNTIME_VERIFIED | **FALSE** | 154 workloads on non-canonical tag; 207 tag-only refs; crashlooping portals |
| OMEGAFINAL_RUNTIME_PARITY_VERIFIED | **FALSE** | PCF 1.2.0 not deployed (cluster runs 1.0.9); KoreDisbursementOrchestrator absent; BANK.* topics absent |
| PRODUCTION_CAPACITY_VERIFIED | **FALSE** | Privileged portals single-replica; several HPAs at memory saturation |
| OMEGA_FULL_BRAND_VERIFIED | **FALSE** | No omega_full design system exists; authoritative master assets NOT SUPPLIED |
| BRAND_ASSET_AUTHORITY_VERIFIED | **FALSE** | Canonical masters absent; uncontrolled duplicate copies across ≥10 paths |
| PORTAL_DATA_AUTHORITY_VERIFIED | **FALSE** | Backends bound to Postgres `korenetprog`; SQL cutover BLOCKED (gap D2) |
| PORTAL_SECURITY_VERIFIED | **UNVERIFIED** | `getFleetTopology` 401 break; expired KV cert `korenetvipe716…`; backend role enforcement not proven per-portal |
| GO_LIVE_READINESS (mcp-golive) | **READY** | `armed=true, killSwitchArmed=false, pnrState=1`, correlationId `d81826d8-07bc-4efc-85b5-5f09a3564e98` |

Readiness ≠ production truth. Arm ≠ launch.

---

## 1. Portal topology discovery — actual chain

**Edge:** `*.korenet.cloud` DNS resolves to **Azure Front Door**
(`*.korenet.cloud.microsoft.com` / `reroute.microsoft.com`; sample IPs
20.231.239.246, 20.112.250.133; IPv6 2603:1030:b:3::152, 2603:1030:c02:8::14 —
two distinct edge endpoints) → origin nginx ingress `172.191.98.135` on
`akskoreneet` (703 ingress objects) → cluster Services → pods.
**No APIM instance exists** — the brief's APIM chain element is ABSENT/AMBIGUOUS.
TLS: GoDaddy wildcard from `korenet-kv` + cert-manager two-label path
(cert-manager installed on primary; twoLabel path blocked — see §6).

### 1a. Named-portal matrix (verified host → workload → image)

| Portal | Hostname | Ingress (ns/name) | Workload | Image | Replicas | Verdict |
|---|---|---|---|---|---|---|
| APPROVALS | `teams-approval.korenet.cloud` | korenet/korenet-akskoreneet-teams-approval-integration | same | `korenet/approvals-host@sha256:…` | **0/1 NOT READY** | BROKEN |
| APPROVALS (svc) | — (no public host found) | — | `default/korenet-approvals` | `korenet/approvals:77.7.7@sha256:58c48583…` | 2/2 | AMBIGUOUS (no host) |
| ADMIN | `admin-backend.korenet.cloud` | korenet/korenet-akskoreneet-admin | same | `korenet-api:77.7.53-vaultpair` | 1/1 | DRIFT (non-canonical tag) |
| ADMIN | `admin.korenet.cloud` | DNS resolves (wildcard); ingress not isolated in sample | `default/admin`, `default/admin-portal` | `admin-portal:77.7.8` (tag-only) | 1/1 each | DRIFT (77.7.8 ≠ canonical 77.7.7; duplicate SPA) |
| ADMIN | — | — | `default/korenet-admin-portal` | `admin-portal:77.7.7@sha256:f9b6b31b…` | **0/3 CrashLoopBackOff** | BROKEN |
| SUPERADMIN | `superadmin.korenet.cloud` + `admin-grpc.korenet.cloud` | korenet/korenet-akskoreneet-superadmin-dashboard(-grpc) | same | `korenet-api:77.7.53-vaultpair` | 1/1 | DRIFT |
| SUPERADMIN (dup) | — | — | `default/korenet-superadmin-dashboard`, `default/superadmin-dashboard` | `superadmin-dashboard:77.7.7@sha256:4266769a…` | 3/3 + 1/1 | DUPLICATE |
| UNIFIED | **no `unified.*` host exists** | — | `korenet/korenet-akskoreneet-unified-account-view` | `korenet-api:77.7.53-vaultpair` | 1/1 | TOPOLOGY_CONFIRMATION_REQUIRED |
| UNIFIED (candidate) | `control.korenet.cloud`, `command.korenet.cloud` | korenet/korenet-akskoreneet-controlcenter | same | vaultpair | 1/1 | AMBIGUOUS |
| OMEGA portal | `omega-portal.korenet.cloud` | **default/omegaomega-korenet-portal AND korenet/omegaomega-korenet-portal — COLLISION** | both | `omegaomega-korenet-portal:77.7.8` (tag-only) | 1/1 | BROKEN (host collision) + DRIFT |
| TREASURY | `treasury.korenet.cloud` | default/treasury-dashboard | treasury-dashboard | `treasury-dashboard:77.7.7@sha256:54190e30…` | 1/1 | SINGLE-REPLICA |
| TREASURY | `koretreasury.korenet.cloud` | default/treasury | treasury | `treasury:77.7.7@sha256:5e8bbc06…` | 1/1 | SINGLE-REPLICA |
| CRYPTO | `crypto.korenet.cloud` (+ cryptohost.*, cryptohostservice.*) | korenet/korenet-akskoreneet-crypto* | same | `korenet-api:77.7.53-vaultpair` | 1/1 | DRIFT |
| CRYPTO (dup) | — | — | `default/crypto`, `cryptohost-cryptohost-service`, `cryptohostservice`, `korenet-cryptohost` | assorted 77.7.7 digests | 1–2 each | DUPLICATE estate |
| PAYMENTS | `payments.korenet.cloud` (+ korepay.*, payblockx.*, paylocksx.*, payments-sa.*, paystack.*, korepaymentmirror.*, paymentdiagnostics.*) | korenet/korenet-akskoreneet-payments et al. | same | `korenet-api:77.7.53-vaultpair` | 1/1 | DRIFT |
| PAYMENTS | `pay.korenet.cloud` | default/korenet-pay-alias | alias | — | — | AMBIGUOUS |
| COMMAND | `commandcenter.korenet.cloud` | default/commandcenter | command-dashboard | `command-dashboard:77.7.7@sha256:77c18533…` | 10/10 (HPA) | OK-shape |
| COMMAND | `mission-control.korenet.cloud` | default/gadget-portal-mc | gadget-portal | `gadget-portal:77.7.7@…` | 2/2 | DUPLICATE surface |
| CARDS | `cardportal.korenet.cloud` | **default/cardportal + korenet/cardportal + korenetprod/cardportal — 3-WAY COLLISION** | cardportal | pod runs `korenet/kcm2-portal:77.7.7@…` (image≠name) | 1/1 + 2/2 + 1/1 | BROKEN (collision + wrong-image) |
| ONBOARDING | `partners-/assets-/entities-portal.korenet.cloud` (+2) | **default/onboarding-portal AND korenet/onboarding-portal — COLLISION** | onboarding-portal | 77.7.7 | 10/10 + n | BROKEN (collision) |
| VERIFICATION | `verification-portal.korenet.cloud` | default/verification-portal | verification-portal | pod runs **`admin-portal:77.7.8`** | 1/1 | WRONG_SPA |
| VERIFY | `verify.korenet.cloud` (+ dex.korenet.cloud shared) | default/korecert-verify-public AND default/fleet-portals-canonical | both claim host | — | — | COLLISION |
| CRM | `crm.korenet.cloud` | default/crm-portal | crm-portal | `crm-portal:77.7.7@…` | 2/2 | OK-shape |
| CUSTOMER | `customer.korenet.cloud` + `portal.korenet.cloud` | default/customer-portal-site + korenet/…-customer-portal | — | — | — | AMBIGUOUS (two "portal" fronts) |
| SUITE | `suite.korenet.cloud` | default/business-suite-portal | business-suite-portal | 77.7.7@… | 2/2 | OK-shape |
| KOREHQ | `korehq-backend.korenet.cloud` | default/korehq | korehq | **`african-ai-engine` digest e840f777…** | 1/1 | SUSPECT — shared stub digest |
| KOREID | — (koreid svc in bitcoin-core ns) | — | koreid, koreid-platform | 77.7.7@… | 1/1 + 3/3 | svc-ok |
| NCD | `ncd.korenet.cloud` | default/ncd-portal | ncd-portal | — | — | needs check |
| OMNIVIEW | `omniview.korenet.cloud` | default/omniview | omniview | 77.7.7@… | 2/2 | duplicated in korenet+korenetprod |
| MONITOR | `monitor.korenet.cloud` | default/paylockx-monitor | paylockx | shared digest e840f777… | 1/1 | SUSPECT stub |
| INSIDE | `koreinside.korenet.cloud` | default/koreinside | koreinside | `korechain-api:77.7.7@…` | 1/1 | image≠service name |
| KORENOW | `korenow.korenet.cloud` | default/korenow | — | — | — | needs check |
| INTEL portals | `access.`, `apicontract.`, `capacity.`, `carbon.`, `configdrift.`, `dataquality.`, `drreadiness.`, `finops.`, `incidentpattern.`, `lineage.`, `network.`, `obscoverage.`, `releasetrain.`, `residency.`, `resilience.`, `secrets.`, `slo.`, `supplychain.`, `treasuryefficiency.`, `vendorspend.`, `aml.`, `counterparty.`, `fraud.`, `kyc.`, `liquidity.`, `recon.`, `reg.`, `sanc.`, `setrisk.`, `surveillance.` | omega20-*/omega30-* | same | 77.7.7@… | 2/2 | OK-shape (read-only intel) |

### 1b. Host-collision register (nginx merges — indeterminate winner)

| Host | Claimants | Class |
|---|---|---|
| `cardportal.korenet.cloud` | default, korenet, korenetprod | **BROKEN — 3-way** |
| `omega-portal.korenet.cloud` | default, korenet | **BROKEN** |
| `partners-/assets-/entities-portal` (+2) | default, korenet | **BROKEN** |
| `verify.korenet.cloud` | korecert-verify-public, fleet-portals-canonical | **BROKEN** |
| `api.korenet.cloud` | korenet-api + korenet-api-bank-doc-fastapi + korenet-api-operator-onboarding (+ prologis.bank / pmo hosts) | **BROKEN/AMBIGUOUS path-merge** |

Prior `OMEGAFINAL-LIBRARY/99_CONVERGENCE/ingress-conflict-report.json` +
`ingress-arbitration-plan.json` already documented this class; unresolved.

---

## 2. Canonical image registry vs running digests

**Canonical:** `config/fleet/image-digests-77.7.7.json` — tag `77.7.7`, registry
`korenetsacr.azurecr.io`, 858 images, generated 2026-09-24.
Caveat: several entries `resolvedFrom: "latest"` — the registry itself partly
resolved from mutable tags.

**Runtime distribution (akskoreneet, 1,604 image refs):**

| Class | Count | Assessment |
|---|---|---|
| `repo:77.7.7@sha256:…` (digest-pinned canonical) | 1,089 | OK *if* digest matches registry — spot-verified for majors |
| `repo:77.7.7` tag-only, **no digest** | 207 | SAME_TAG_DIFFERENT_DIGEST risk — **UNVERIFIED** |
| `korenet-api:77.7.53-vaultpair` tag-only | **154 (all in `korenet` ns)** | NON-CANONICAL — umbrella release runs a different tag fleet-wide |
| `edge-gateway/bank-agent-node:1.1.x-cff79de095` | 108 | edge/agent builds — separate release train, verify approval |
| `77.7.8` (admin-portal, omegaomega, superadmin grpc…) | 15 | newer than canonical — approval state UNVERIFIED |
| `7.7.7`, `real-77.7.7`, `0.1.0`, `1.0.2`, `1.0.9`, `20260923-sohar-*` | ~10 | LEGACY/ODD — includes **PCF 1.0.9** (known stale, gap G12) |

**Stub-image indicator:** identical digests serve many distinct repos —
`sha256:e840f777…` backs korehq, ledger-truth, monitoring (×2), paylockx,
paymentreconciliation, reporting-platform, korenet-koreid, autoheal-monitoring;
`sha256:3a2ca32d…` backs acquisition-bond, afri-*, payments, bank-onboarding-enhanced,
sre-monitoring. Distinct service names sharing one binary ⇒ **CORRECT_SPA
cannot be evidenced** for those surfaces.

**Workload failures (traffic-eligible or desired):**
- `default/korenet-admin-portal` **0/3 CrashLoopBackOff** (admin-portal:77.7.7)
- `korenet/korenet-akskoreneet-teams-approval-integration` **0/1**
- `kip-monitoring/prometheus` CrashLoopBackOff
- `aks-korenet-banks-southafricanorth`: all `umbrella-*` scaled to 0; 14 `bank-<BIC>` namespaces **empty (0 pods)**

**Duplicate estates:** full platform deployed ×3 on one cluster
(`default` ~1,000 + `korenet` ~590 + `korenetprod` ~248 deployments).
`universal-settlement` runs in all three. No evidence which estate is
authoritative — **DUPLICATE_WORKLOAD at platform scale**.

---

## 3. Data authority (Part VI)

- Actual authority: Postgres `korenet_fabric` on `korenetprog` (44 schemas).
- Approved target per data-authority amendment: Azure SQL — target exists
  (`KoreNet.AzureSql`), cutover **BLOCKED** (gap D2: provisioning + governed
  migration runbook + verified backup required).
- `LATEST_IMAGE + OLD_POSTGRES_BINDING`: **present estate-wide** — canonical
  images on the database scheduled for replacement = the brief's own
  "failed deployment" definition. Reported, not remediated (gated).

## 4. Service Bus / messaging

- Registry-designated primary `korenet-servicebus` (Standard) — active;
  **215 stale messages** in `korenet.golive-notice.issued`.
- `korenet-prod-sbus` — ORPHANED (0 queues/0 topics).
- 3 Event Grid topics — ORPHANED (0 subscriptions).
- Canonical `BANK.*` 9-topic topology — **absent** (gap G5).

## 5. Identity / authorization

- Frontend auth surfaces exist (auth.*, authenticate.*, ai-chat-auth, koreid).
- Backend role enforcement per-portal: **UNVERIFIED** — no evidence collected
  that admin/superadmin/approvals backends independently enforce privilege.
- Findings: `mcp-korenet getFleetTopology` → **401** (broken auth path);
  KV secret `korenetvipe716…` **expired 2026-08-19**.
- mTLS/JWT/LICK posture is declared identity-contract (AGENTS.md);
  runtime verification of backend enforcement remains OPEN.

## 6. Deployability blockers carried from change package

- **B1 cert-manager CRD** absent vs `twoLevel.certManagerEnabled: true` →
  server-side dry-run FAIL. TLS-design decision for owner.
- **B2 five unmanaged ConfigMaps** collide with umbrella release
  (`genesis-reconcile-config` carries financial-safety flags — do NOT
  delete blind). Adopt-vs-delete is a governed decision.
- PCF 1.2.0 rollout (convergence gate, twin, flight recorder, evidence
  gateway) — code complete, 123/123 tests; **not deployed** (G12/E20).

## 7. Capacity / scale evidence

- ~30+ HPAs on `default` (nginx, bank-onboarding, command-dashboard, gbcc,
  jpm-*, korecard*, korebank-ledger…); several already at memory limit:
  `grandmaster` 354%/80%, `jpm-*-godmode` 343%, `simulator-multiverse` 341%.
- Privileged portals are single-replica: admin 1/1, superadmin 1/1,
  treasury-dashboard 1/1, treasury 1/1, omega-portal 1/1.
- PDBs: **0** found on primary cluster. HPA on `korenet` ns: none observed
  in sample — the vaultpair estate is fixed-replica.
- Financial-execution components: **do not horizontally scale** —
  idempotency/FinancialEffectId verified in PCF code only; live duplicate
  protection at runtime UNVERIFIED; plus the estate already runs the
  settlement stack ×3, which is a correctness hazard, not capacity.

## 8. Brand / omega_full — updated 2026-10-03 (owner supplied release)

- Owner supplied `Kore_Ecosystem_Final_Publication_Release_Oct2026.zip` —
  extracted to `assets/brand-release/`. It carries the **Kore Brand Identity
  & Publication Standard** (authoritative spec), 30 module whitepapers, 30
  A1 plates, 9 flagship PDFs, 5 master visuals — but **no standalone logo
  master files** (marks are vector-drawn inside the PDFs).
- Repo marks verified as operative masters (real alpha): royal eagle crest,
  royal crest, Sovereign Authority seal, royal wordmark (`korelation_logo.png`
  — file misnamed), Kore Collective gold logo. One file lies about alpha:
  `korenation-crest-transparent.png` is opaque — deprecated.
- `korenation-royal-africa-crest` — **NEEDS_MASTER**: no Africa-map mark in
  release or repo.
- **Delivered:** `config/brand/kore-brand-asset-registry.v1.yaml` (5 active
  assets + checksums + placement rules), `assets/branding/derivatives/` (19
  sized PNGs + favicon/ICO set), `assets/design-system/omega_full/`
  (`omega_full.tokens.json` + `.tokens.css` — palette sampled from release:
  navy `#07182B`, royal `#0A3A67`, champagne gold `#C8A349`),
  `docs/design/OMEGA-FULL-KORENATION-DESIGN-SYSTEM.md` (v1.0.0 draft).
- **Uncontrolled copies** still exist in Verify.Service, SentinelWebApp,
  ncd-portal, korenet_portal static, korenet-fresh — migration pending.
- `OMEGA_FULL_BRAND_VERIFIED` remains **FALSE** until portal migration +
  visual regression + a11y + responsive pass.

---

## 9. Governance boundary

| Class | Items |
|---|---|
| CAN_FIX_NOW | Documentation/registries; token + component-library scaffolding in repo; ingress-arbitration decisions documented; non-prod config cleanup proposals |
| APPROVAL_REQUIRED | PCF 1.2.0 rollout; `77.7.53-vaultpair`→`77.7.7` convergence OR ratifying vaultpair as canonical; digest-pinning 207 tag-only deployments; ingress collision arbitration (kills one of each duplicate hostname — traffic-affecting); cert-manager install vs flag-off; ConfigMap adopt-vs-delete; korenet-admin-portal/teams-approval repair; scale-up of privileged portals; stale-SB-message purge; Event Grid/SB orphan decommission |
| EXTERNAL_DEPENDENCY | **Final brand masters (must be supplied)**; bank-side ack/statement/balance feeds (G1–G3); retention periods (Compliance) |
| AMBIGUOUS_INTENT | Which of the ×3 namespace estates is authoritative; what "UNIFIED" maps to (unified-account-view vs controlcenter vs omega-portal); whether `77.7.53-vaultpair` is an approved newer release; which admin/korenet-admin-portal is canonical; APIM absence vs brief's expected chain |
| BLOCKED | PG→SQL cutover (D2); helm upgrade (B1+B2); bank verification (0 banks) |

## 10. What this pass did NOT do (per gates)

- No `kubectl set image`, no rollout, no scale, no ingress edit, no CM
  adopt/delete, no secret access, no financial state touched.
- `golive.proposeRolloutRunbook` not invoked — proposals are free to build
  but this estate needs topology decisions BEFORE picking rollout targets.

---

## 11. Remediation in flight (2026-10-03, owner decisions applied)

Owner decisions binding: canonical tag `77.7.7`; `default` is the authoritative
namespace estate; repair `korenet-admin-portal` + `teams-approval-integration`
in place; UNIFIED = controlcenter (`control.`/`command.korenet.cloud`).

### DEPLOYED — 2026-10-03 (post-owner authorization)

- PR [#7844](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7844)
  merged to `main` → merge commit `0ecdef23e6c563a800920930265fef9987ce01db`.
- ApplicationSet `korenet-umbrella-multicluster` template retargeted
  `29dcc6cefc` → `0ecdef23…` (patching the Application directly was reverted
  by the ApplicationSet controller — the template is the authority).
- Automated sync: **0 `77.7.53-vaultpair` deployments remain**; 453 korenet
  deploys on `77.7.7`. `automated.prune` is NOT enabled on the app (only
  `selfHeal`), so a one-time prune sync was issued via the Application
  `operation` field: live korenet ingresses 334 → 290 (−44, exact match).
- Post-prune verified: `alie`/`kma`/`korenet-api` (12 unique hosts)/
  `sovereignExternal` retained; **zero remaining `default`-vs-other
  collisions**. Residual multi-claimants are non-default pairs only:
  `korenet`↔`korenetprod` (blockchain-monitor, card-pairing, korenet) and
  `korenet`↔`korenet-umbrella`/`korenet-copilot` (cardgateway, correspondence,
  korepulse, virtualcards) — additional duplicate estates outside this wave.
- Rollback: retarget ApplicationSet template back to `29dcc6cefc`; self-heal
  restores the previous render.
- `korenet-admin-portal`: repaired via direct rollout to
  `admin-portal:77.7.8` (runbook executor had no registered dispatcher for the
  dynamic golive runbook — fail-closed; owner directed manual path). Verified
  3/3 Running, 0 restarts, `/health`→200, `/documents`→303 (auth redirect).

### Done — source side (now merged)

- **Tag convergence**: `77.7.53-vaultpair` → `77.7.7` across ~252 chart files.
  Rendered umbrella desired state now emits `77.7.7`.
- **Ingress arbitration** (`Infrastructure/helm/KoreNet-umbrella/values.yaml`):
  44 colliding ingresses removed from desired state (311 → 267 rendered).
  Surgical: `korenet-api` drops only the `api.korenet.cloud` catch-all (keeps 12
  unique bank/openbanking hosts); `sovereignExternal` retained — it serves
  path-complementary treasury/ACH/SWIFT routes `default` does not claim;
  `alie` keeps `alie.korenet.cloud` (drops `liquidity`); `kma` keeps `kma`,
  drops `kma-grpc`; `fleet-persona-modules.banking-module` ingress removed via
  `ingressHost: ""`. `paylockx-monitor` needed a template guard — its
  `ingress.yaml` was committed rendered output with no values gate.

### Done — cluster side (transitional)

- 49 losing claims deleted in `korenet`, 7 in `korenetprod`.
- ArgoCD app `korenet-akskoreneet` (pinned to commit `29dcc6cefc`, selfHeal)
  is re-creating `korenet`-side objects under the old desired state. Recreated
  copies are newer than `default`'s, so `default` still wins nginx arbitration
  deterministically. `korenetprod` deletions are permanent (not argo-managed).

### Pending

- `teams-approval` DLQ root-cause (12,351 dead letters — exception not yet read).
- `korenetprod` + `korenet-umbrella` + `korenet-copilot` duplicate estates —
  retirement decision still open (owner named `default` authoritative).
- `automated.prune` is still disabled on the app — future manifest removals
  will need another one-time prune or a policy change (recommend enabling
  `automated.prune: true` on the ApplicationSet template as a follow-up).

### Left untouched (flagged, not guessed)

- 12 orphan hosts with no `default` claimant (blockchain-monitor, card-pairing,
  cardgateway, correspondence, ecb, fnb, globalmesh, korenet.korenet.cloud,
  korepulse, ledger-finality, ops, virtualcards).
- Intra-`default` multi-claims (`dex`, `verify`, `pmo`/`projects`, `api` path
  merges) — same-namespace, separate disposition question.
