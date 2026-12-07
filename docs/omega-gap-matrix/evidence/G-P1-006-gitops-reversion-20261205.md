# G-P1-006 — GitOps reversion & residual contested ingress claims

Generated 2026-12-05T13:56:02.735605Z from live cluster audit (audit_ingress_host_ownership.py).

Steady state after ArgoCD auto-heal: **65 contested path collisions** across 720 ingresses / 803 hosts.

Live kubectl remediation of GitOps-managed ingresses is reverted by ArgoCD (apps `korenet-akskoreneet`, `kip-platform` — both OutOfSync/Degraded). Durable fix = edit desired state on the ArgoCD-tracked branch (`main` for korenet-umbrella).

## Contested clusters

| Cluster | Claims | Winner (serving) | Loser(s) |
|---|---|---|---|
| api.korenet.cloud route-split | 35 paths | korenet-akskoreneet-korenet-api-sovereign-external (umbrella, 33) + korenet-api-public (2) | default/korenet-api* route-split x14 + korenet/korenet-api* x2 |

| accounts.korenet.cloud / | 1 | korenet/korenet-akskoreneet-unified-account-view -> korenet-akskoreneet-unified-account-view | korenet/korenet-akskoreneet-accounts-orchestrator |
| api-origin.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| assets.korenet.cloud / | 1 | korenet/controlcenter -> controlcenter-frontend | korenet/korenet-akskoreneet-controlcenter |
| barclays.bank.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| bhb.bank.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| boa.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| cardportal.korenet.cloud / | 1 | default/cardportal -> cardportal | korenet/cardportal |
| command.korenet.cloud / | 1 | korenet/controlcenter -> controlcenter-frontend | korenet/korenet-akskoreneet-controlcenter |
| control.korenet.cloud / | 1 | korenet/controlcenter -> controlcenter-frontend | korenet/korenet-akskoreneet-controlcenter |
| dstar.bank.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| eib.bank.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| entities.korenet.cloud / | 1 | korenet/controlcenter -> controlcenter-frontend | korenet/korenet-akskoreneet-controlcenter |
| entitires.korenet.cloud / | 1 | korenet/controlcenter -> controlcenter-frontend | korenet/korenet-akskoreneet-controlcenter |
| fidelity.bank.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| fnb.korenet.cloud /api | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| globalmesh.korenet.cloud / | 1 | korenet/globalmesh-dashboard -> globalmesh-dashboard | korenet/korenet-akskoreneet-globalmesh |
| jpm.bank.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| jpmorgan.bank.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| korecard-grpc.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korecard-grpc -> korenet-akskoreneet-korecard-grpc | korenet/korecard-grpc |
| korecard.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korecard -> korenet-akskoreneet-korecard | korenet/korecard |
| monetary-v2.korenet.cloud / | 1 | korenet/monetary-v2-evidence -> monetary-v2-evidence | korenet/korenet-akskoreneet-monetary-v2-evidence |
| nvc.bank.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| one.korenet.cloud / | 1 | default/onekore -> one-korenet | korenet/korenet-akskoreneet-onekore |
| openbanking.korenet.cloud / | 1 | korenet/korenet-akskoreneet-korenet-api -> korenet-akskoreneet-korenet-api | korenet/korenet-api |
| ops.korenet.cloud / | 1 | korenet/ops-dashboard -> command-dashboard | korenet/korenet-akskoreneet-controlcenter |
| partners.korenet.cloud / | 1 | korenet/controlcenter -> controlcenter-frontend | korenet/korenet-akskoreneet-controlcenter |
| quantum-handshake.korenet.cloud / | 1 | korenet/quantum-handshake -> quantum-handshake | korenet/korenet-akskoreneet-quantum-handshake |
| quest.korenet.cloud / | 1 | korenet/korenet-akskoreneet-quest -> korenet-akskoreneet-quest | korenet/korenet-akskoreneet-quest-dashboard |
| stripe-injector.korenet.cloud / | 1 | default/korenet-stripe-webhook-injector -> korenet-stripe-webhook-injector | korenet/korenet-akskoreneet-stripe-webhook-injector |
| swiftnet.korenet.cloud / | 1 | default/koreswiftnet -> koreswiftnet | korenet/korenet-akskoreneet-koreswiftnet |

## Root cause

- Umbrella chart (Infrastructure/helm/korenet-umbrella) internally clean: 0 duplicate hosts across 388 subcharts.
- Conflicts are umbrella-vs-external: standalone helm releases (controlcenter, korecard, onekore, globalmesh-dashboard, koreswiftnet, quantum-handshake, stripe-webhook-injector, monetary-v2-evidence, cardportal) and the default-ns korenet-api* route-split family vs korenet-ns korenet-api* copies.
- api.korenet.cloud has THREE claimant sets: umbrella sovereign-external monolith (wins 33 paths), korenet/korenet-api + korenet/korenet-api-sovereign-external, and 14 default-ns route-split ingresses. Canonical router must be designated; the other two sets removed at source.
- Winner/loser backends often differ (e.g. control.korenet.cloud: controlcenter-frontend vs korenet-akskoreneet-controlcenter-frontend) — flipping winners is a routing change, not cosmetic.

## Remaining work

1. Owner/architecture decision: canonical owner per contested host (umbrella GitOps vs standalone release vs route-split).
2. Edit manifests on ArgoCD-tracked branch; let sync remove shadowed claims (keep-current-winner = zero-impact dedupe).
3. Re-run audit until --fail-on-contested passes; CI gate currently red at 65.

## Live state preserved from earlier remediation

- 104 non-GitOps shadowed ingresses stayed deleted; korenet-cloud-wildcard (*.korenet.cloud false-health) remains deleted.
- fleet-portals-canonical patched (dex.korenet.cloud removed) — held.
- korenet/korenet-api* and default/korenet-api* route-split ingresses recreated 2026-12-05 ~13:27Z by GitOps/restore.
