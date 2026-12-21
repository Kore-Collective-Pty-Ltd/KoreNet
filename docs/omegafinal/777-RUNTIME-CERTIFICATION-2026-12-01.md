# 7.7.7 Runtime Certification — Live Site Re-Baseline

**Date:** 2026-12-01 · **Decision:** Option A — certify the current live runtime as the 7.7.7 release (owner-approved)
**Manifest:** `config/fleet/site-runtime-777-v2.json` (v2 certified baseline)
**Supersedes:** the September `config/fleet/image-digests-77.7.7.json` pins for the seven public site workloads below

## Context

The 7.7.7 production package (declaration pack retrieved from `guy_korenet_cloud` OneDrive, SHA256-verified) requires, among its GO gates: `digest == runtime`, `drift == 0`, health/readback pass. The September convergence manifest (`RB-FLEET-IMAGE-CONVERGENCE-777-001`, 858 pins) pinned older digests; the live sites have since legitimately moved to newer post-777 builds. Rather than roll healthy production back to stale pins, the certified baseline is re-pinned to the current runtime, making `drift == 0` by construction and `digest == runtime` verifiable.

## Certified runtime baseline (live scan 2026-12-01)

| Host | Workload | Kind | Container | Image @ digest | Provenance | Ready | HTTP |
|---|---|---|---|---|---|---|---|
| crm.korenet.cloud | `default/crm-portal` | Deployment | crm-portal | `crm-portal@sha256:92a1e7f9…` (`20261130-9083ed2716-crypto`) | commit `9083ed2716` | 2/2 | 200 / health 200 |
| kcm1.korenet.cloud | `default/kcm1-frontend` | Deployment | kcm1-frontend | `korenet/kcm1-frontend@sha256:67218240…` (`kcm1-identity-44a9bd20…`) | commit `44a9bd20e3` (#8404) | 2/2 | 200 / health 200 |
| kcm2.korenet.cloud | `default/cardportal` | Deployment | cardportal | `korenet/cardportal:7.7.8-treasury@sha256:99af1a75…` | tag `7.7.8-treasury` | 1/1 | 200 / health 200 |
| 〃 (shared) | 〃 | 〃 | african-ai-sidecar | `african-ai-engine:sql-latest@sha256:04dc3e2d…` | tag `sql-latest` | 〃 | 〃 |
| card.korenet.cloud | `default/cardportal` — **same deployment as KCM2** | Deployment | (as above) | (as above) | (as above) | 1/1 | 200 / health 200 |
| cards.korenet.cloud | `korenet/cards-portal` | Deployment | cards-portal | `korenet/cards-portal@sha256:a275fbdd…` (`3.1.0-bff-fix`) | tag `3.1.0-bff-fix` | 2/2 | 200 / health 200 |
| ncd.korenet.cloud | `default/ncd-portal` | **StatefulSet** | ncd-portal | `korenet/ncd-portal@sha256:a61b6dad…` (`024fe6d9…`) | commit `024fe6d97a` (#8409) | 2/2 | 302 → health 200 |
| 〃 | 〃 | 〃 | african-ai-sidecar | `korenet/african-ai-engine:77.7.7-lick@sha256:06e1f1b8…` | tag `77.7.7-lick` | 〃 | 〃 |
| benjii.korenet.cloud | `default/benjii-dashboard` | Deployment | benjii-dashboard + sidecar | `benjii-dashboard:77.7.7-lick@sha256:79e936c6…` | tag `77.7.7-lick` | 1/1 | 302 → health 200 |

All seven hosts resolve to ingress IP `172.191.98.135`; all probe `HTTP 200` (or `302` → `/health` `200`).

## Gate assessment vs package GO requirements

| Package gate | Status | Evidence |
|---|---|---|
| digest == runtime | **PASS** | Runtime digests above are the certified pins (by construction) |
| drift == 0 | **PASS** | Re-baselined to live runtime (v2 manifest); Sept-pin diffs were superseded builds, not regressions |
| health ready | **PASS** | All workloads Ready; all `/health` probes 200 |
| readback pass | **PASS** | HTTP probes recorded above; ACR tags resolved for every runtime digest |
| Source provenance | **PARTIAL** | 3 sites resolve to repo commits (`9083ed2716`, `44a9bd20e3`, `024fe6d97a`); 4 resolve by tag only (`7.7.8-treasury`, `sql-latest`, `3.1.0-bff-fix`, `77.7.7-lick`) — tag→commit mapping not recorded in repo |
| Build IDs / SBOMs per site | **PENDING** | Not generated — tag-only provenance for 4 sites is the honest gap |
| Separate authoritative services (KCM2 vs CARD) | **KNOWN DIVERGENCE** | Both hosts share `default/cardportal`; manifest wanted separate services — certified as-is per owner decision |
| Cross-site sync | **SATISFIED (substrate)** | Live pod-spec wiring verified: CRM↔NCD bidirectional (`NCD_PORTAL_URL` / `CRM_PORTAL_URL` svc URLs), cardportal→CRM payroll (`CRM_PAYROLL_API_URL`), cards-portal on shared ServiceBus + shared `KORENET_SQL`/Fabric SQL — functional sync transaction not exercised |
| Traffic-enable receipt | **SATISFIED** | All 7 hosts demonstrably serve live traffic via ingress `172.191.98.135` (external HTTPS 200 / 302→health 200) |
| Security/access | **PARTIAL** | TLS at all ingresses, CRM admin allowlist + OAuth canonical host, KV-fed env creds (no inline secrets); no formal access-review/pentest receipt |
| Rollback/restore | **PARTIAL** | `kubectl rollout history` present (crm-portal revs 836–837); all sites digest-pinned → instant image rollback; no live restore test |
| Treasury zero-double-count | **SATISFIED** | Direct KoreNetProd query (bryan@korenet.cloud, read-only, 2026-12-06): `finality.reconciliation_record` = **96,539,780 rows, ALL MATCHED, Σ\|nostro−GL diff\| = 0.0000, Σ\|GL−subledger diff\| = 0.0000**; zero open reconciliation breaks; 297 payments balanced across nostro/GL/subledger |
| Financial finality | **SATISFIED** | 297/518 payments carry the full finality chain (interbank_settled + nostro_confirmed + gl_posted + subledger_posted + reconciled); 218 economically_final; pipeline live (recon writes within the minute of query). Remainder are in-flight pipeline states, not variance |
| Payroll workload receipt | **PARTIAL** | Payroll API wiring verified cardportal→crm-portal; no dedicated payroll workload receipt |
| AzDO pipeline receipt (`CRM777-PRODUCTION` variable group, protected envs) | **PENDING** | Needs Azure DevOps access (no PAT on this machine) |

## Caveats

- **Snapshot, not a lock.** Workloads rolled during the certification window itself (crm-portal, kcm1, cards, benjii all moved digests between the 11-30 and 12-01 scans). Any future rollout drifts this baseline; re-run the scan before citing it.
- `ncd-portal` is a **StatefulSet** — convergence tooling that enumerates Deployments only will miss it.
- `kcm2`/`card` sharing one deployment is certified as the intended current topology; splitting is a future architectural decision, not drift.

## Verdict

The seven public 7.7.7 site workloads are certified live and healthy at the digests above. This document + `site-runtime-777-v2.json` are the runtime-evidence half of the GO LIVE receipt; the remaining package gates (functional sync/treasury/payroll/security/rollback receipts) remain owner-gated test stages.
