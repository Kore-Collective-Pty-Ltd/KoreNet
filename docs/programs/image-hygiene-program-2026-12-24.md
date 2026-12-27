# KoreNet estate container-image hygiene program — 2026-12-24

**Status:** analysis and program document only. No cluster mutation is proposed or implied by this file.  
**Scan basis:** read-only `kubectl get deploy -A -o json`, captured 2026-12-24 approximately 18:35 UTC from the production AKS estate; registry prefix `korenetsacr.azurecr.io/` is normalized off image references below.  
**Repository basis:** `main` at scan time, including `docs/evidence/lick-heartbeat-validation-gap-2026-12-24.json`.

## 1. Executive summary

The estate has real image fragmentation, but the live scan does **not** support the simplifying statement that 126 deployments are running mutable implicit `:latest` images. The exact facts are more nuanced:

- The scan contains **2245 Deployments** and **762 distinct primary-container image references**.
- **2154 of 2245 Deployments (95.9%) are digest-pinned** in their primary container. **91** use a mutable tag without a digest. **Zero** use a truly untagged, undigested image reference.
- The supposed untagged `korenet-api` population is actually `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a`: tagless, but digest-pinned and therefore immutable. `IfNotPresent` on that reference is not the mutable-`:latest` frozen-at-first-pull trap. The real trap is **unknown provenance**: repository operating orders say never sha-pin an image that cannot be traced to a commit.
- The two dominant `77.7.7` reference shapes — `korenet-api:77.7.7@sha256:7c2f...` and tagless `korenet-api@sha256:7c2f...` — resolve to the **same image digest**. Much of the visible fragmentation is reference-shape drift rather than binary divergence. It still causes provenance, rollback, GitOps and restart-control problems.
- **341 distinct Deployments / 625 replicas** touch `korenet-api` in at least one container or init container across six namespaces. In primary containers the figure is **339 Deployments / 622 replicas**. Of those primary-image deployments: **280 unrelated base-image dependents**, **45 bank-connector/bridge workloads**, **9 settlement-critical workloads**, and **5 central/umbrella API workloads**.
- The four externally routed central API surfaces already run `korenet-api:20261224-main-lickfix1` after the LICK remediation: `default/korenet-api`, `default/korenet-korenet-api`, `korenet/korenet-api`, and `korenet/korenet-akskoreneet-korenet-api`. `korenet/korenet-umbrella-korenet-api` remains on `20261221-sweeperfix`.
- `universal-settlement` remains deliberately separate on `korenet-api:20261221-sweeperfix` in `default` and `korenet`. This is settlement-critical and was correctly excluded from the earlier ingress-path mass action.
- The Helm source of truth is currently dangerous: the `korenet-api` chart default still points at the legacy `korenetsacr.azurecr.io/korenet/api` repository, while `values-adopt.yaml` overrides only a digest. Because the chart template prefers `image.digest`, a Helm convergence can render a legacy repository with a digest belonging to the `korenet-api` lineage. Separately, 73 umbrella entries carry contradictory tag/digest material. Fixing GitOps provenance is therefore Phase 0, before any fleet restart.

## 2. Inventory method and classification model

Inventory is grouped by the **primary container image** of each Deployment. Supplementary all-container checks include init and ephemeral containers. Classification is deployment-level, then aggregated per image group. Precedence is:

1. `central-api-lick` — exact central API surfaces and the LICK validation plane.
2. `settlement-critical` — `universal-settlement` and deployments/images with settlement in the name.
3. `bank-connector-bridge` — bank, edge, rail, bridge and named connector workloads.
4. `korenet-api-base-dependent` — workloads using `korenet-api` but not in the classes above.
5. `other` — everything else.

This is an operational heuristic, not a service ownership assertion. Several image groups are mixed; the appendix exposes the category breakdown rather than hiding it. In particular, `central-api-lick` includes LICK tooling/dashboards as part of the validation plane, while the strict externally routed API surface is only the four deployments named above.

### 2.1 Deployment classification totals

| Class | Deployments | Operational meaning |
|---|---:|---|
| Central API / LICK plane | 16 | 4 strict external API surfaces + umbrella API + LICK services/tooling |
| Settlement-critical | 29 | settlement-named services, including universal settlement |
| Bank connector / bridge | 1007 | bank agents, edge gateways, bank validators, rails and bridge components |
| `korenet-api` base dependent | 282 | unrelated workloads reusing the API image; includes 2 deployments where it is a secondary container |
| Other | 911 | purpose-built services, platform components, observability, chain services, external images |
| **Total** | **2245** | |

### 2.2 Image reference types

| Primary-reference type | Image groups | Deployments | Pull-policy distribution |
|---|---:|---:|---|
| `tag+digest` | 278 | 912 | Always=597, IfNotPresent=315 |
| `digest-only (tagless)` | 416 | 1242 | Always=608, IfNotPresent=634 |
| `mutable tag, no digest` | 68 | 91 | Always=31, IfNotPresent=60 |
| `untagged mutable :latest` | 0 | 0 | — |

Across all container/init/ephemeral image references, the scan found **zero truly untagged references**. It found 2203 digest-bearing references and 105 tagged references without a digest.

## 3. `korenet-api` fragmentation findings

### 3.1 Primary-container reference table

| Primary image reference | Deployments | Replicas | Pull policies | Classification breakdown |
|---|---:|---:|---|---|
| `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | 197 | 361 | Always=117, IfNotPresent=80 | bank-connector-bridge=23, korenet-api-base-dependent=171, settlement-critical=3 |
| `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | 125 | 238 | Always=93, IfNotPresent=32 | bank-connector-bridge=20, korenet-api-base-dependent=101, settlement-critical=4 |
| `korenet-api:20261224-main-lickfix1` | 4 | 7 | Always=2, IfNotPresent=2 | central-api-lick=4 |
| `korenet-api@sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` | 4 | 4 | Always=4 | bank-connector-bridge=2, korenet-api-base-dependent=2 |
| `korenet-api:20261221-sweeperfix` | 3 | 6 | Always=1, IfNotPresent=2 | central-api-lick=1, settlement-critical=2 |
| `korenet-api:77.7.7@sha256:500a5cd463150922cc661fd39f44c02139c5bd9925153754f8f026562688bc92` | 2 | 2 | Always=2 | korenet-api-base-dependent=2 |
| `korenet-api:20261201-282d5a977e` | 2 | 2 | Always=2 | korenet-api-base-dependent=2 |
| `korenet-api:20261122-853bffc4f7` | 1 | 1 | Always=1 | korenet-api-base-dependent=1 |
| `korenet-api:77.7.8-sbusfix-20261221` | 1 | 1 | Always=1 | korenet-api-base-dependent=1 |

Two additional non-primary references must not be lost:

| Deployment | Container | Image | Pull policy |
|---|---|---|---|
| `default/korenet-korenet-api` | init `sync-fleet-manifests` | `korenet-api:77.7.7@sha256:38d78e74ac0a8df4908741519b41f5001f55166adcd42e83894868fa297cb502` | `IfNotPresent` |
| `korenet/korenet-api-abnamro` | init `apk-setup` | `korenet-api:20261130-293f89745e` | `IfNotPresent` |

### 3.2 The “untagged” group and imagePullPolicy

There is **no exact `korenet-api` implicit-`:latest` reference** in any scanned container. The tagless population is the immutable digest-only reference `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a`.

For its 125 primary-container Deployments:

- `IfNotPresent`: **32**
- `Always`: **93**

Because the reference is digest-pinned, neither policy can drift to a new `:latest` binary. `IfNotPresent` still matters operationally: it increases dependence on node cache state and makes reference normalization less visible, but it is not the worst mutable-tag trap. The dominant risk remains that `7c2f0562933c...` is not currently traceable in-repo to a commit/build lineage.

<details>
<summary>Tagless digest-only deployments using <code>IfNotPresent</code> (32)</summary>

- `default/korenet-spot-commodity-exchange` — replicas `1`
- `default/korenet-superadmin-http` — replicas `1`
- `default/korenet-transaction-gate` — replicas `1`
- `default/module-registry` — replicas `10`
- `default/morrison` — replicas `1`
- `default/msteams` — replicas `1`
- `default/nodes` — replicas `1`
- `default/nomfc-community` — replicas `1`
- `default/nostro` — replicas `1`
- `default/nts` — replicas `1`
- `default/omnibridge` — replicas `1`
- `default/shadow-balancing` — replicas `1`
- `default/skr-issuance` — replicas `1`
- `default/smartcity` — replicas `1`
- `default/spot-commodity-exchange` — replicas `1`
- `default/sre-monitoring` — replicas `10`
- `default/stripe-injector` — replicas `1`
- `default/sustainable-gold` — replicas `1`
- `default/tenant-provisioning` — replicas `10`
- `default/testnet-rpc` — replicas `1`
- `default/toggle` — replicas `1`
- `default/topology-topology` — replicas `1`
- `default/transaction-gate-transaction-gate` — replicas `1`
- `default/uma-grpc` — replicas `1`
- `korenet/korenet-ledger` — replicas `1`
- `korenet/korenet-umbrella-atomic-settlement` — replicas `1`
- `korenet/korenet-umbrella-korenet-msteams` — replicas `1`
- `korenet/korenet-umbrella-morrison` — replicas `1`
- `korenet/korenet-umbrella-uma` — replicas `1`
- `korenet/kors-golive-svc` — replicas `1`
- `korenet-umbrella/rrr-ecosystem-service` — replicas `1`
- `korenet-umbrella/sahara-sands-service` — replicas `1`

</details>

<details>
<summary>Tagless digest-only deployments using <code>Always</code> (93)</summary>

- `default/korenet-razorpay` — replicas `1`
- `default/korenet-rrr` — replicas `1`
- `default/korenet-topology` — replicas `1`
- `default/settlement-module-settlement` — replicas `1`
- `korenet/compliance-dashboard` — replicas `1`
- `korenet/configmap-governance` — replicas `2`
- `korenet/cqo` — replicas `2`
- `korenet/credit-reconciler` — replicas `1`
- `korenet/credit-settlement` — replicas `1`
- `korenet/frontend-server` — replicas `1`
- `korenet/gbcc` — replicas `10`
- `korenet/genesis-reconcile` — replicas `1`
- `korenet/grandmaster` — replicas `2`
- `korenet/jpm-primeval-source` — replicas `2`
- `korenet/korenet-akskoreneet-bridge-deployment` — replicas `1`
- `korenet/korenet-akskoreneet-bridge-eth-btc` — replicas `1`
- `korenet/korenet-akskoreneet-bridge-tron-eth` — replicas `1`
- `korenet/korenet-akskoreneet-bullion-backed-carbon` — replicas `1`
- `korenet/korenet-akskoreneet-carbon-credits` — replicas `1`
- `korenet/korenet-akskoreneet-cardprocessor` — replicas `10`
- `korenet/korenet-akskoreneet-cardtokenvault` — replicas `10`
- `korenet/korenet-akskoreneet-cases` — replicas `2`
- `korenet/korenet-akskoreneet-certifications` — replicas `1`
- `korenet/korenet-akskoreneet-chain-deployment` — replicas `1`
- `korenet/korenet-akskoreneet-channel-sa` — replicas `2`
- `korenet/korenet-akskoreneet-clearing-sa` — replicas `2`
- `korenet/korenet-akskoreneet-community-projects-tax` — replicas `1`
- `korenet/korenet-akskoreneet-compliance-policy` — replicas `1`
- `korenet/korenet-akskoreneet-compliance-sa` — replicas `2`
- `korenet/korenet-akskoreneet-deploy-job` — replicas `1`
- `korenet/korenet-akskoreneet-devinai-integration` — replicas `1`
- `korenet/korenet-akskoreneet-diamond-certification` — replicas `1`
- `korenet/korenet-akskoreneet-digitalbridge` — replicas `1`
- `korenet/korenet-akskoreneet-emirates-islamic-bank-module` — replicas `1`
- `korenet/korenet-akskoreneet-energy-credits` — replicas `1`
- `korenet/korenet-akskoreneet-korenet-api-client` — replicas `1`
- `korenet/korenet-akskoreneet-koreone-card-issuance` — replicas `1`
- `korenet/korenet-akskoreneet-koreops` — replicas `1`
- `korenet/korenet-akskoreneet-korepay` — replicas `1`
- `korenet/korenet-akskoreneet-korepayx` — replicas `1`
- `korenet/korenet-akskoreneet-korerouter` — replicas `1`
- `korenet/korenet-akskoreneet-koresettlement` — replicas `1`
- `korenet/korenet-akskoreneet-koresshdelivery` — replicas `1`
- `korenet/korenet-akskoreneet-koretunnel` — replicas `1`
- `korenet/korenet-akskoreneet-korevalues` — replicas `1`
- `korenet/korenet-akskoreneet-korevault-credit-reconciliation` — replicas `1`
- `korenet/korenet-akskoreneet-korevault-ledger` — replicas `1`
- `korenet/korenet-akskoreneet-korevault-master` — replicas `1`
- `korenet/korenet-akskoreneet-korevaultdao` — replicas `1`
- `korenet/korenet-akskoreneet-kraken` — replicas `1`
- `korenet/korenet-akskoreneet-ledger-core` — replicas `2`
- `korenet/korenet-akskoreneet-ledger-layers` — replicas `30`
- `korenet/korenet-akskoreneet-mesh` — replicas `1`
- `korenet/korenet-akskoreneet-morrison` — replicas `1`
- `korenet/korenet-akskoreneet-nft` — replicas `1`
- `korenet/korenet-akskoreneet-node-management` — replicas `1`
- `korenet/korenet-akskoreneet-nomfc-community` — replicas `1`
- `korenet/korenet-akskoreneet-nostro-management` — replicas `1`
- `korenet/korenet-akskoreneet-nvidiaaifoundry-integration` — replicas `1`
- `korenet/korenet-akskoreneet-okx` — replicas `1`
- `korenet/korenet-akskoreneet-omnibridge` — replicas `1`
- `korenet/korenet-akskoreneet-omnifinal-mx` — replicas `1`
- `korenet/korenet-akskoreneet-onekore` — replicas `2`
- `korenet/korenet-akskoreneet-payblockx` — replicas `1`
- `korenet/korenet-akskoreneet-payment-diagnostics` — replicas `1`
- `korenet/korenet-akskoreneet-paymentreconciliation` — replicas `1`
- `korenet/korenet-akskoreneet-payments` — replicas `1`
- `korenet/korenet-akskoreneet-payments-sa` — replicas `1`
- `korenet/korenet-akskoreneet-paystack` — replicas `1`
- `korenet/korenet-akskoreneet-physical-storage-network` — replicas `1`
- `korenet/korenet-akskoreneet-playbook-service` — replicas `1`
- `korenet/korenet-akskoreneet-quantum-handshake` — replicas `1`
- `korenet/korenet-akskoreneet-validation-gate` — replicas `1`
- `korenet/korenet-akskoreneet-vip-portal` — replicas `1`
- `korenet/korenet-akskoreneet-visibility-engine-sa` — replicas `2`
- `korenet/korenet-akskoreneet-workflow-job` — replicas `1`
- `korenet/korenet-data` — replicas `1`
- `korenet/koreswiftnet` — replicas `5`
- `korenet/ledger-dashboard` — replicas `1`
- `korenet/module-registry` — replicas `2`
- `korenet/onboarding-portal` — replicas `2`
- `korenet/one-dashboard` — replicas `1`
- `korenet/orchestration` — replicas `1`
- `korenet/rail-maturity-scoring` — replicas `2`
- `korenet/rails-provisioning` — replicas `2`
- `korenet/regulatory-gateway` — replicas `1`
- `korenet/reporting-platform` — replicas `2`
- `korenet/satellite-verification` — replicas `1`
- `korenet/sentinel-chat` — replicas `2`
- `korenet/sentinel-dashboard` — replicas `1`
- `korenet/sentinel-ledger-finality` — replicas `1`
- `korenet/sentinel-live-monitor` — replicas `10`
- `korenet/vale` — replicas `1`

</details>

### 3.3 Central API / LICK state

| Deployment | Current primary image | Pull | Replicas | Notes |
|---|---|---|---:|---|
| `default/korenet-api` | `korenet-api:20261224-main-lickfix1` | `IfNotPresent` | 2 | external ingress/API surface |
| `default/korenet-korenet-api` | `korenet-api:20261224-main-lickfix1` | `IfNotPresent` | 1 | external ingress/API surface |
| `korenet/korenet-api` | `korenet-api:20261224-main-lickfix1` | `Always` | 2 | external ingress/API surface |
| `korenet/korenet-akskoreneet-korenet-api` | `korenet-api:20261224-main-lickfix1` | `Always` | 2 | external ingress/API surface |
| `korenet/korenet-umbrella-korenet-api` | `korenet-api:20261221-sweeperfix` | `IfNotPresent` | 1 | umbrella/internal API surface; no external ingress object observed in targeted read |

Ingress reads show the strict API surfaces behind hosts including `api.korenet.cloud`, `api-origin.korenet.cloud`, `openbanking.korenet.cloud`, `standardbank.bank.korenet.cloud`, and multiple bank-specific hostnames. LICK runtime components are mostly digest-pinned, but `kip-system/lick-controller` is on mutable `korenet-lick:77.7.7` without a digest.

## 4. Repository cross-reference

Lexical search of `Infrastructure/helm/` and `k8s/` produced these pin locations for the live fragmented tags:

| Tag / lineage | Repository pin state |
|---|---|
| `20261224-main-lickfix1` | Exactly 3 hits, all in `Infrastructure/helm/korenet-umbrella/values-adopt.yaml`: `itt-dashboard` line 12684, `korecrm` line 14608, `vale` line 22864. These are unrelated base workloads, not the central API surfaces. No hit in `k8s/`. |
| `20261223-main-overlay2` | No Helm/k8s pin; appears only in evidence/documentation. |
| `20261221-sweeperfix` | No Helm/k8s pin. Live `universal-settlement` and umbrella API are therefore manually drifted or generated outside this source. |
| `77.7.8-sbusfix-20261221` | No Helm/k8s pin. |
| `20261122-853bffc4f7` | No Helm/k8s pin. |
| `20261201-282d5a977e` | One Helm hit: `Infrastructure/helm/korenet-umbrella/charts/ledger-dashboard/values.yaml:10`, with digest `sha256:4121943f4e5febf6fe9d04fc22c32db6e242404a93638f81afa8204d9453bee7` at line 11. |
| `77.7.7` | 782 lexical hits across 419 Helm YAML source files after excluding generated `rendered.yaml`; many are chart defaults rather than effective overrides. Only four `77.7.7` strings occur in `k8s/`, none a `korenet-api` image pin. |

Material GitOps hazards discovered:

1. **Central chart repository is legacy.** `Infrastructure/helm/korenet-umbrella/charts/korenet-api/values.yaml:43-47` defaults to `korenetsacr.azurecr.io/korenet/api`, tag `77.7.61-endpoints`, digest `sha256:077df4acf411b19798fbc54f40183b3d1e16891b79219b3669680d9f725e64e4`. Repository operating orders identify `korenet/api` (extra slash) as the stale November lineage.
2. **Umbrella override is incomplete.** `values-adopt.yaml:23962-23963` sets only `image.digest: sha256:7c2f...` for `korenet-api`, without correcting repository or tag. `charts/korenet-api/templates/deployment.yaml:68` renders `repository@digest` whenever digest exists. The effective GitOps shape can therefore combine the legacy repository with a digest from the correct repository lineage.
3. **73 adopted umbrella workloads carry contradictory pin material.** In `values-adopt.yaml`, their tag is `77.7.7@sha256:500a5cd463150922cc661fd39f44c02139c5bd9925153754f8f026562688bc92` while their digest field is `sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a`. Because chart templates prefer digest, the digest-only live population is explained; the embedded tag digest is misleading and must be removed or corrected.
4. **Settlement desired state disagrees with live state.** `values-appset.yaml` has `universal-settlement` at `tag: "20261206-8de021277d"` around lines 3248-3251, while live `default/universal-settlement` and `korenet/universal-settlement` run `20261221-sweeperfix`.
5. **Most live central API state is not represented by the searched values.** The live `20261224-main-lickfix1` central API rollout was manual/out-of-band relative to these files; a future Helm convergence could regress it.

## 5. Phased program

### Phase 0 — Pin and make provenance coherent (no fleet restart yet)

> **Status 2026-12-26: source corrections EXECUTED** (commit `26f57b998f6`).
> Central chart repo corrected to `korenetsacr.azurecr.io/korenet-api` with tag
> `20261224-main-lickfix1` (contradictory cross-repo digest dropped);
> `values-appset` universal-settlement tag advanced to `20261224-main-lickfix1`
> (now matches live); all 73 contradictory `tag@sha256`+digest pairs in
> `values-adopt` normalized to `tag: "77.7.7"` + digest `7c2f0562…` (verified
> live under the korenet-api repo, 125 deployments); ~170 legacy `korenet/api`
> references rewritten across charts, rendered manifests, desired-state JSON and
> deploy scripts. Historical docs/receipts/evidence deliberately untouched.
> **Phase 0 continued 2026-12-26 (second pass):**
> - Canonical manifest generated: `config/images/canonical-korenet-api-manifest.json`
>   via `Scripts/generate_image_manifest.py` — 341 consumers classified
>   (11 central-api, 22 bank-connector, 34 settlement-critical, 274 base-dependent).
>   This doubles as the per-workload owner/criticality enumeration (action 6).
> - CI admission policy live: `Scripts/validate_image_refs.py` +
>   `.github/workflows/image-hygiene-guard.yml` — blocks legacy repo, floating
>   tags, bare refs, contradictory tag@sha256 pairs. Baseline run is CLEAN after
>   fixing 40 residual violations (mssql 2022-latest, sql-latest, korenet:latest,
>   six `:latest` estate imageRefs, relayer/onboarding registry typos).
> - `korenet/korenet-umbrella-korenet-api` advanced to `20261224-main-lickfix1`
>   (rolled out clean). LICK runtime components verified on purpose-built pinned
>   images — Phase 1 central-API inventory is now fully on the fixed lineage.
> Phase 0 actions 1/5/6 delivered; remaining open Phase 0 risk is only
> accidental-reconciliation blast radius (freeze/diff-gate auto-sync stands).

**Objective:** stop mutable/unknown references and make GitOps incapable of rolling the estate backwards before any broad restart is attempted.

Actions:

1. Build the canonical image manifest: image repository → tag → digest → source commit → build pipeline/run → intended services. Required unknowns are `7c2f0562933c...`, `500a5cd46315...`, `266e05da90cd...`, `38d78e74ac0a...`, `20261221-sweeperfix`, `77.7.8-sbusfix-20261221`, `20261122-853bffc4f7`, and `20261130-293f89745e`. If a digest cannot be traced, treat it as unknown provenance and plan roll-forward rather than validating it archaeologically.
2. Correct the central chart repository to `korenetsacr.azurecr.io/korenet-api`; never use `korenetsacr.azurecr.io/korenet/api` for new deployments.
3. Normalize Helm image schema: either `tag` or `digest`, never a tag containing `@sha256` plus a different `digest` field. Prefer a unique dated/commit tag plus digest for production traceability.
4. Reconcile `values-adopt.yaml`, `values-appset.yaml`, chart defaults, and rendered state before Helm/Argo convergence. In particular, central API desired state must equal the current LICK-fixed lineage or a newer validated main build.
5. Add CI/admission policy: no implicit `:latest`, no mutable floating tags such as `sql-latest`, no unexplained digest, no legacy `korenet/api` repository, and no contradictory tag/digest pair.
6. Enumerate owner, criticality, data-plane dependency and in-flight-operation constraints for every `korenet-api` dependent. The appendix inventory is the starting list, not proof of ownership.

Exit criteria: zero truly untagged references; zero legacy-repository references in source; every production digest resolves to a commit/build; Helm diff shows no unintended image rollback; a per-wave rollback manifest exists.

**Blast radius:** Git/source and policy only if executed without applying rendered manifests. The main risk is accidental reconciliation during source correction; freeze automatic sync or diff-gate it until image output is verified.

### Phase 1 — Central API and LICK validation plane

**Objective:** keep the externally routed API surfaces on the current main-built LICK-fixed lineage, represent that state in GitOps, and pin it immutably.

Recommended order (one deployment at a time, never parallel):

1. `korenet/korenet-umbrella-korenet-api` — internal/umbrella surface; validates Helm rendering without direct external ingress blast radius, but it is `Recreate`, so schedule it as a deliberate single-pod interruption.
2. `korenet/korenet-api` — external but horizontally paired.
3. `korenet/korenet-akskoreneet-korenet-api` — bank ingress and dotnet-bridge target.
4. `default/korenet-api` — external ingress surface.
5. `default/korenet-korenet-api` — currently `Recreate`; treat as a planned disruption unless strategy is first corrected through the normal gated deployment process.
6. LICK runtime components (`lick`, `korenet-lick`, `licksovereign`, controller), then LICK dashboards/CLI/tooling.

Validation gates per step: pod readiness; `/health` and `/health/ready`; ingress 200 through at least one public host and one bank host; canonical LICK probe true; fleet heartbeat validation sustained near the post-repair level; no new 5xx or auth regression; open-banking account lookup smoke; no increase in central error logs. Because the four strict surfaces already run `20261224-main-lickfix1`, Phase 1 should mostly be source/digest normalization rather than another binary upgrade.

Rollback guidance: capture the exact pre-change image, revision and replica state. Revert the single deployment image/reference if validation fails. Do **not** roll back to `20261223-main-overlay2` as a routine action: evidence records that it predates the per-agent LICK validation repair. If the LICK-fixed build itself is bad, roll forward to the next validated build or restore the immediately prior validated digest after owner review.

### Phase 2 — Settlement-critical alignment

> **Status 2026-12-26: EXECUTED — 28/28 rolled out clean.** Evidence:
> `docs/evidence/image-hygiene-phase2-settlement-2026-12-26.json`. All four waves
> (observability, workers, facades/modules, authority/clearing) on
> `20261224-main-lickfix1`. Exclusions per program: universal-settlement already
> ahead; ledger-layers/cardtokenvault deferred to Phase 3 high-replica wave.

**Objective:** align settlement services only after central validation is stable and settlement-specific evidence confirms compatibility.

Strict inventory: 29 settlement-critical Deployments / 41 replicas. `default/universal-settlement` (2 replicas, `Recreate`) and `korenet/universal-settlement` (3 replicas) use `20261221-sweeperfix`; settlement authority/clearing and several settlement modules use the `77.7.7` API base; many other settlement services already use purpose-built digest-pinned images.

Recommended order:

1. Settlement observability, dashboards, read-only intelligence/MCP services.
2. Reconciliation/credit-settlement workers with no direct finality authority.
3. Atomic settlement services and settlement module facades.
4. `settlement-authority` and `settlement-clearing` instances.
5. `korenet/universal-settlement`.
6. `default/universal-settlement` last because it uses `Recreate` and can interrupt service.

Validation gates: no active crossing/runbook transition in the blast window; settlement ingress/health clean; ledger post succeeds and is visible; bank post succeeds and funds remain spendable on the bank system; finality/audit events continue; reconciliation delta remains zero or explained; no duplicate posting after restart. Validate idempotency explicitly before moving replicas.

Rollback guidance: roll only at a quiescent boundary. Never roll settlement authority/clearing backward across a schema or event-contract migration. If a post-start defect is discovered after state transition, prefer roll-forward repair plus reconciliation evidence over a binary rollback that can duplicate or lose in-flight effects.

### Phase 3 — Base-image dependents and connector migration

**Objective:** eliminate use of `korenet-api` as a convenient general-purpose base, or replace it with an explicitly maintained shared base image that has its own lifecycle, CVE cadence, provenance and compatibility contract.

Recommended sub-waves:

1. **Pilot low-blast singletons:** stateless dashboards, reports, admin tools, non-authority workers, one replica each. Use these to validate build, deployment, observability and rollback mechanics.
2. **Module fleets:** tokenization, carbon/commodity, governance, marketplace and tenant-module workloads in small namespace batches.
3. **High-replica shared internals:** `ledger-layers` (30), `satellite-feed` (20), and the 10-replica fleets (`cardprocessor`, `cardtokenvault`, `tenant-provisioning`, `module-registry`, `sentinel-live-monitor`, `sre-monitoring`, `fx`, `ucc`, `ufg`, `tokenization`, Teams integration and similar). Roll one deployment at a time with surge capacity confirmed.
4. **Bank connector/bridge components on the API base:** 45 primary-image deployments. Canary one low-criticality connector/region, then proceed bank-by-bank. Do not batch correlated connectors for the same bank, corridor or ledger-sync path.
5. **Residual client/regulatory API derivatives:** `korenet-api-client`, `korenet-api-abnamro`, `korenet-api-ecb-regulatory`, including their init containers.
6. **Everything else with mutable non-digest tags:** platform and third-party images, after KoreNet-owned services are coherent.

Migration decision per workload, in order:

- use an existing purpose-built image if one already exists and is functionally equivalent;
- build a purpose-built image where startup command/configuration diverges;
- otherwise move to a maintained shared base explicitly named as such (not `korenet-api`) and record the owner, rebuild cadence and downstream contract.

Exit criterion: no production workload uses `korenet-api` unless it is actually serving the central API contract, or an explicit owner-approved exception exists with expiry.

## 6. Blast radius, ordering constraints and why mass rollout was deferred

A simultaneous restart of every deployment touching `korenet-api` would affect **341 Deployments / 625 replicas** across six namespaces. That is a fleet-wide event, not an API-service rollout. 8 of those Deployments use `Recreate`; one has zero replicas. High-replica examples include:

| Replicas | Deployment | Strategy |
|---:|---|---|
| 30 | `korenet/korenet-akskoreneet-ledger-layers` | `RollingUpdate` |
| 20 | `default/satellite-feed` | `RollingUpdate` |
| 10 | `korenet/sentinel-live-monitor` | `RollingUpdate` |
| 10 | `korenet/korenet-akskoreneet-ufg` | `RollingUpdate` |
| 10 | `korenet/korenet-akskoreneet-ucc` | `RollingUpdate` |
| 10 | `korenet/korenet-akskoreneet-tokenization` | `RollingUpdate` |
| 10 | `korenet/korenet-akskoreneet-teams-teams-integration` | `RollingUpdate` |
| 10 | `korenet/korenet-akskoreneet-kore-orch` | `RollingUpdate` |
| 10 | `korenet/korenet-akskoreneet-kcsa` | `RollingUpdate` |
| 10 | `korenet/korenet-akskoreneet-fx` | `RollingUpdate` |
| 10 | `korenet/korenet-akskoreneet-cardtokenvault` | `RollingUpdate` |
| 10 | `korenet/korenet-akskoreneet-cardprocessor` | `RollingUpdate` |

`Recreate` deployments touching the image:

- `default/bitcoin-node` — replicas `1`
- `default/korenet-korenet-api` — replicas `1`
- `default/universal-settlement` — replicas `2`
- `korenet/acquisition-bond` — replicas `1`
- `korenet/korenet-akskoreneet-korevault-ledger` — replicas `1`
- `korenet/korenet-api-abnamro` — replicas `1`
- `korenet/korenet-api-ecb-regulatory` — replicas `1`
- `korenet/korenet-umbrella-korenet-api` — replicas `1`

Ordering constraints:

- Central API/LICK must be correct before fleet agents, heartbeat-dependent automation or ingress validation are used as rollout signals.
- Settlement authority/clearing/universal settlement must not restart during active settlement transitions; ledger and bank-post validation must surround every step.
- Bank connectors can have correlated corridor, liquidity, ledger-sync and reporting effects even when individually stateless. Edge/bank batches must avoid shared-corridor overlap.
- High-replica base dependents can create node CPU/memory pressure, cold-start SQL/Redis/Service Bus connection storms and ACR pull bursts even when each pod is stateless.
- Most `77.7.7` pods already run the same digest, so reference normalization changes little binary behavior but still causes the same restart blast radius. That cost should not be paid in one indiscriminate event.

Mass rollout was deferred for good reasons:

1. The active incident was central LICK validation; only ingress API surfaces needed immediate correction.
2. `universal-settlement` was known settlement-critical and intentionally excluded.
3. There was no canonical digest→commit provenance map for the dominant `7c2f...` image.
4. The Helm source is internally inconsistent and can roll workloads backwards or into a legacy repository shape.
5. The API image is a base for hundreds of unrelated workloads; service-specific startup, state, migration and dependency behavior had not been validated.
6. A fleet-wide restart would have been an unbounded production event immediately after restoring the heartbeat plane.

## 7. Operating controls after migration

- Release images only with unique dated/commit or semantic tags and a recorded digest. Never reuse `77.7.7` as a moving compatibility label.
- Keep a machine-readable image provenance manifest in the repository and require it in deployment review.
- Report image-reference shape drift separately from binary drift. Tag+digest and digest-only references to the same digest are operationally equivalent bytes but should still be normalized deliberately.
- Run this inventory weekly and alert on: new implicit latest, new legacy repository, unknown digest, contradictory tag/digest, mutable tag without expiry, and `korenet-api` appearing in a workload outside the API allow-list.
- Treat Helm/chart default changes as production-impacting because umbrella inheritance is broad.

## Appendix A — Focused `korenet-api` primary-container deployment inventory

All 339 Deployments whose primary container is a `korenet-api` reference. Classification is heuristic per section 2.

| Deployment | Replicas | Strategy | Image | Pull | Class |
|---|---:|---|---|---|---|
| `korenet/korenet-akskoreneet-corridor-management` | 1 | `RollingUpdate` | `korenet-api:20261122-853bffc4f7` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korevault-api` | 1 | `RollingUpdate` | `korenet-api:20261201-282d5a977e` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korevault-worker` | 1 | `RollingUpdate` | `korenet-api:20261201-282d5a977e` | `Always` | `korenet-api-base-dependent` |
| `default/universal-settlement` | 2 | `Recreate` | `korenet-api:20261221-sweeperfix` | `IfNotPresent` | `settlement-critical` |
| `korenet/korenet-umbrella-korenet-api` | 1 | `Recreate` | `korenet-api:20261221-sweeperfix` | `IfNotPresent` | `central-api-lick` |
| `korenet/universal-settlement` | 3 | `RollingUpdate` | `korenet-api:20261221-sweeperfix` | `Always` | `settlement-critical` |
| `default/korenet-api` | 2 | `RollingUpdate` | `korenet-api:20261224-main-lickfix1` | `IfNotPresent` | `central-api-lick` |
| `default/korenet-korenet-api` | 1 | `Recreate` | `korenet-api:20261224-main-lickfix1` | `IfNotPresent` | `central-api-lick` |
| `korenet/korenet-akskoreneet-korenet-api` | 2 | `RollingUpdate` | `korenet-api:20261224-main-lickfix1` | `Always` | `central-api-lick` |
| `korenet/korenet-api` | 2 | `RollingUpdate` | `korenet-api:20261224-main-lickfix1` | `Always` | `central-api-lick` |
| `korenet/korenet-akskoreneet-cardcorrespondence` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:500a5cd463150922cc661fd39f44c02139c5bd9925153754f8f026562688bc92` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korevirtualcardmanager` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:500a5cd463150922cc661fd39f44c02139c5bd9925153754f8f026562688bc92` | `Always` | `korenet-api-base-dependent` |
| `default/admin-backend` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/bank-onboarding-enhanced` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/bitcoin-node` | 1 | `Recreate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `default/blockchainswiftbridge` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/bonds` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/bridge-bsc-polygon` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/bridge-tron-eth` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/btc` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/certifications` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/community-projects-tax` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/compliance` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/configmap-governance` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/corridor` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/deploy-job` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/diamond-certification` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/digitalbridge` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/emirates-islamic-bank-module` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/energy-credits` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/etherscan` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/fiatbridge` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/flashloan` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/form-43-101` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/frontliners` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/fux-token` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/gadget` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/gfv-tokens` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/globalpassport` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/gold-tourism` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/grafana-dashboard` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/grandmaster` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/green-bonds` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/help-token` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/iot-rfid-tracking` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/itt` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/jurist` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/keymanagement` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/keymanager` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/kip` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/kore-jpm-gateway-v2` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `default/kore-jpm-regulator-hologram` | 3 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `default/kore-jpm-visibility-godmode` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/korechain-rpc-kore` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/koredex` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/korefleet` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/korehq-backend` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/korenet-akskoreneet-koredoctor` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `default/korenet-api-client` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/korenet-fx` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/korenet-workflow-job` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `default/korepayx` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/ledger-truth-grpc` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/onekore` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/orchestration` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/payments` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/paystack` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/physical-storage-network` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/rail-maturity-scoring` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/reconciliation` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/regulatory` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/rememberme` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/reporting-platform` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/revolut` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/rpc` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/rrr` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/sahara` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/satellite-feed` | 20 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/satellite-verification` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/sentinel-ledger-finality` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/sentinel-live-monitor` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/unify` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/uv` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/vale` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/vault-execution-grpc` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/vaults` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/verify-module-verify` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `default/workflow-job` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/ws-rpc` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `koreid-deals/koreid-deals` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/acquisition-bond` | 1 | `Recreate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/bank-onboarding-enhanced` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/blockchain-monitor` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/kore-jpm-simulator-multiverse` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korecard` | 7 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korechain-validators` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-admin` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-afri-commodity-nexus` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-afri-token` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-alie` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-apikoremesh` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-approvals` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-azureeventgrid-integration` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-balkc-ledger` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-banks` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-bankserv-sa` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-benjii-allocation` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-benjii-commandcenter` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-binance` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-bitcoin-service` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-bitcoinservice` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-blockchainswiftbridge` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-bonds` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-ethereum-node` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-fiatbridge` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-flashloan` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-flashloan-service` | 0 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-flashmint` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-form-43-101` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-frontliners` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-fux-token` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-fx` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-gfv-tokens` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-glcontrol-sa` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-global-restriction-revocation` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-global-sync` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-globalmesh` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-globalmesh-dashboard` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-globalpassport` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-gold-tourism` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-governance` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-governance-audit` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-governance-dashboard` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-governance-governance` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-grafana-dashboard` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-green-bonds` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-help-token` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-hummingbird` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-iot-rfid-tracking` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-itt` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-jurist` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-kcsa` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-keymanagement` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-kip` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-kore-orch` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-kore-reconcile` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korecardgateway` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korechain-orchestration` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korecrm` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-koredex` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-koredoctor` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-koreexchange` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korefleet` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-koreguard` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-koreid` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-quest` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-rails` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-reconciliation-cron` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-rememberme` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-revolut` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-risk-engine` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-rrr` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-sa-payment-visibility` | 6 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-sahara` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-satellite-feed` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-security` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-security-enforcement` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-sentinel-ledger-finality` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-sentinel-persona` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-settlement-authority` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `settlement-critical` |
| `korenet/korenet-akskoreneet-settlement-clearing` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `settlement-critical` |
| `korenet/korenet-akskoreneet-shadow-balancing` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-signalr-integration` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-skr-issuance` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-smart-contract-deployment` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-smartcity` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-smartcontract` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-sniffsniff` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-sovereign-escrow` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-sovereignbridge` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-spot-commodity-exchange` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-stablecoin` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-supersonic` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-sustainable-gold` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-teams-integration` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-teams-teams-integration` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-threat-defense` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-toggle-management` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-token-launch` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-tokenization` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-topology` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-transaction-gate` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-treasury-sa` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-ucc` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-ufg` | 10 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-unified-account-view` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-unify` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-usa` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-uv` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-vale` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/sentinelcli` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/settlements-dashboard` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `settlement-critical` |
| `korenet/sn-core-omega-endstate` | 3 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/sre-monitoring` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/tenant-identity` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/tenant-provisioning` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet-bridges/koreid` | 2 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `koresafe-wallets/vale-network-integration` | 1 | `RollingUpdate` | `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/itt-dashboard` | 1 | `RollingUpdate` | `korenet-api:77.7.8-sbusfix-20261221` | `Always` | `korenet-api-base-dependent` |
| `default/korenet-korenet-api-client` | 1 | `RollingUpdate` | `korenet-api@sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-api-abnamro` | 1 | `Recreate` | `korenet-api@sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-api-client` | 1 | `RollingUpdate` | `korenet-api@sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-api-ecb-regulatory` | 1 | `Recreate` | `korenet-api@sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` | `Always` | `bank-connector-bridge` |
| `default/korenet-razorpay` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `default/korenet-rrr` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `default/korenet-spot-commodity-exchange` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/korenet-superadmin-http` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/korenet-topology` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `default/korenet-transaction-gate` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/module-registry` | 10 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/morrison` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/msteams` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/nodes` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/nomfc-community` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/nostro` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/nts` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/omnibridge` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `default/settlement-module-settlement` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `settlement-critical` |
| `default/shadow-balancing` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/skr-issuance` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/smartcity` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/spot-commodity-exchange` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/sre-monitoring` | 10 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/stripe-injector` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/sustainable-gold` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/tenant-provisioning` | 10 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/testnet-rpc` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/toggle` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/topology-topology` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/transaction-gate-transaction-gate` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `default/uma-grpc` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/compliance-dashboard` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/configmap-governance` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/cqo` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/credit-reconciler` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/credit-settlement` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `settlement-critical` |
| `korenet/frontend-server` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/gbcc` | 10 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/genesis-reconcile` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/grandmaster` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/jpm-primeval-source` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-bridge-deployment` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-bridge-eth-btc` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-bridge-tron-eth` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-bullion-backed-carbon` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-carbon-credits` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-cardprocessor` | 10 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-cardtokenvault` | 10 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-cases` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-certifications` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-chain-deployment` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-channel-sa` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-clearing-sa` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-community-projects-tax` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-compliance-policy` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-compliance-sa` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-deploy-job` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-devinai-integration` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-diamond-certification` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-digitalbridge` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-emirates-islamic-bank-module` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-energy-credits` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korenet-api-client` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-koreone-card-issuance` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-koreops` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korepay` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korepayx` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korerouter` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-koresettlement` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `settlement-critical` |
| `korenet/korenet-akskoreneet-koresshdelivery` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-koretunnel` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korevalues` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korevault-credit-reconciliation` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korevault-ledger` | 1 | `Recreate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korevault-master` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-korevaultdao` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-kraken` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-ledger-core` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-ledger-layers` | 30 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-mesh` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-morrison` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-nft` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-node-management` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-nomfc-community` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-nostro-management` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-nvidiaaifoundry-integration` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-okx` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-omnibridge` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-omnifinal-mx` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-onekore` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-payblockx` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-payment-diagnostics` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-paymentreconciliation` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-payments` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-payments-sa` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-paystack` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/korenet-akskoreneet-physical-storage-network` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-playbook-service` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-quantum-handshake` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-validation-gate` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-vip-portal` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-visibility-engine-sa` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-akskoreneet-workflow-job` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-data` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/korenet-ledger` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/korenet-umbrella-atomic-settlement` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `settlement-critical` |
| `korenet/korenet-umbrella-korenet-msteams` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/korenet-umbrella-morrison` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `bank-connector-bridge` |
| `korenet/korenet-umbrella-uma` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/koreswiftnet` | 5 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/kors-golive-svc` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet/ledger-dashboard` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/module-registry` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/onboarding-portal` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/one-dashboard` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/orchestration` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/rail-maturity-scoring` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/rails-provisioning` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `bank-connector-bridge` |
| `korenet/regulatory-gateway` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/reporting-platform` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/satellite-verification` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/sentinel-chat` | 2 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/sentinel-dashboard` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/sentinel-ledger-finality` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/sentinel-live-monitor` | 10 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet/vale` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `Always` | `korenet-api-base-dependent` |
| `korenet-umbrella/rrr-ecosystem-service` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |
| `korenet-umbrella/sahara-sands-service` | 1 | `RollingUpdate` | `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `IfNotPresent` | `korenet-api-base-dependent` |

## Appendix B — Full primary-image group inventory

Each row is one normalized primary-container image reference. “Deployments” is the number of Deployment objects in that group; examples are truncated for readability. Digest-bearing rows collectively satisfy the digest-pin listing requirement.

| Image reference | Type | Deployments | Replicas | Pull policies | Classification breakdown | Example deployments |
|---|---|---:|---:|---|---|---|
| `korechain-validator:77.7.7@sha256:fff82ae17c569f21cc2fce11bee7143367dc1a7ed716894368deb8740bd4339b` | `tag+digest` | 303 | 308 | Always=301, IfNotPresent=2 | bank-connector-bridge=301, other=2 | default/korechain-validator, korenet-bridges/korechain-validator, korenet-validators/bridge-arena-avalanche, +300 more |
| `korechain-validator@sha256:76f7af90a167c7639c0033d71b4050a367fcc48cc3bcc6c409c57aff299c4fa0` | `digest-only (tagless)` | 248 | 250 | Always=247, IfNotPresent=1 | bank-connector-bridge=248 | korenet-validators/bridge-arena-algorand, korenet-validators/bridge-arena-amitis, korenet-validators/bridge-arena-arbitrum, +245 more |
| `korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `tag+digest` | 197 | 361 | Always=117, IfNotPresent=80 | bank-connector-bridge=23, korenet-api-base-dependent=171, settlement-critical=3 | default/admin-backend, default/bank-onboarding-enhanced, default/bitcoin-node, +194 more |
| `korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | `digest-only (tagless)` | 125 | 238 | Always=93, IfNotPresent=32 | bank-connector-bridge=20, korenet-api-base-dependent=101, settlement-critical=4 | default/korenet-razorpay, default/korenet-rrr, default/korenet-spot-commodity-exchange, +122 more |
| `bank-agent-node@sha256:54454fd260b8a7b57316ed6410d8a830ff6900e10ffdd3d84dc6e3930d4706c1` | `digest-only (tagless)` | 117 | 117 | IfNotPresent=117 | bank-connector-bridge=117 | default/bank-of-ceylon-london-agent-node, default/bni-agent-node, default/bochk-agent-node, +114 more |
| `bank-ledger-sync@sha256:666d7444fb8a8ccf92bab8b3c9105b366cacca77daf8f3d6bbbd0352e6fbde25` | `digest-only (tagless)` | 111 | 111 | IfNotPresent=111 | bank-connector-bridge=111 | default/bank-of-ceylon-london-ledger-sync-worker, default/bni-ledger-sync-worker, default/bochk-ledger-sync-worker, +108 more |
| `korenet/korechain-validators@sha256:cb793acc11b83dd4c63ae3b00dcd6aa589e7137a5db646ceb0bc343bad88ecf1` | `digest-only (tagless)` | 75 | 82 | IfNotPresent=75 | other=75 | korenet-validators/algorand-validator, korenet-validators/amitis-validator, korenet-validators/arbitrum-validator, +72 more |
| `korenet/korechain-validators:77.7.7@sha256:999c363168abe4989b58e241d89086e8203da10b5457e57a8ecb0c5728aa8bd1` | `tag+digest` | 40 | 43 | Always=2, IfNotPresent=38 | bank-connector-bridge=40 | bitcoin-core/korechain-validator, bitcoin-supersonic/korechain-validator, korenet-validators/mode-validator, +37 more |
| `edge-gateway@sha256:2e8a9354b5d56fed00b8879775590ba77adcd39dc48a0f7e019cf2200c4bc210` | `digest-only (tagless)` | 38 | 76 | IfNotPresent=38 | bank-connector-bridge=38 | korenet/edge-abn-amro-westeurope, korenet/edge-absa-uganda-eastafrica, korenet/edge-anz-australiaeast, +35 more |
| `korebridge:77.7.7@sha256:5caf45dc21d660a755c52bb9ea8033835ea51efab1547939d4a56ce7b6fec7c3` | `tag+digest` | 19 | 32 | Always=2, IfNotPresent=17 | bank-connector-bridge=19 | default/korebridge, korenet-bridges/avalanche-arbitrum-bridge, korenet-bridges/bitcoin-bsc-bridge, +16 more |
| `korenet/african-ai-engine:77.7.7@sha256:6dab73a11c81d97f25d0363bd0da11aab29a29c11f1258aa99d05063f138a54e` | `tag+digest` | 11 | 14 | Always=10, IfNotPresent=1 | bank-connector-bridge=1, korenet-api-base-dependent=2, other=8 | default/africa-dashboard, default/african-ai-engine, default/azureaifoundry, +8 more |
| `sb-event-archiver@sha256:f8ba28f39d07cfb20e6b462d947917a56cd739c8462a3d28229fb8b8a9ced843` | `digest-only (tagless)` | 10 | 10 | IfNotPresent=10 | other=10 | korenet/sb-archiver-edge, korenet/sb-archiver-errors, korenet/sb-archiver-fleet, +7 more |
| `korenet/african-ai-engine@sha256:06e1f1b835c56e83d07911a953fe74829908b563abd553f396939e0a88837448` | `digest-only (tagless)` | 7 | 18 | Always=7 | other=7 | default/korenet-sentinel-persona, default/omegaomega-korenet-portal, default/omniview, +4 more |
| `nginx:1.27-alpine` | `mutable tag, no digest` | 6 | 7 | IfNotPresent=6 | bank-connector-bridge=5, other=1 | default/teams-static-tabs, korenet/abnamro-iso20022-credentials-page, korenet/ecb-regulatory-credentials-page, +3 more |
| `admin-portal:77.7.7@sha256:de74256ee57e1e55afe938f1f546c2404f04b5545df632de6a07f8789b595dd8` | `tag+digest` | 5 | 8 | Always=4, IfNotPresent=1 | other=5 | default/admin, default/admin-portal, default/korenet-admin-portal, +2 more |
| `koreoracle@sha256:e38bda79704e3a4df4e4993b7a54f9ae3783b49edfe0f10e65afa9b8d073b1af` | `digest-only (tagless)` | 5 | 7 | Always=2, IfNotPresent=3 | bank-connector-bridge=1, other=4 | korenet-bridges/koreoracle, korenet/korenet-akskoreneet-koreoracle, korenet/koreoracle, +2 more |
| `korepulse:77.7.7@sha256:8c411a6118f066e86ceabfb7712dd2fe1b7730bba55f30014fa1b4969e52c4af` | `tag+digest` | 5 | 5 | Always=1, IfNotPresent=4 | bank-connector-bridge=1, other=4 | bitcoin-core/korepulse, bitcoin-supersonic/korepulse, korenet-bridges/korepulse, +2 more |
| `african-ai-engine@sha256:04dc3e2da8e60d3107c016b47c219ec9ef4084c3c086b261d391e10e92c9c559` | `digest-only (tagless)` | 4 | 4 | Always=4 | other=4 | default/cardportal, default/cardportal-k777, default/globalmesh-dashboard, +1 more |
| `autoheal-monitoring:77.7.7@sha256:de73b9c0ce4ab5531313a454138dd2a8eef7b402c11f118e7f8bdf93e1ebe204` | `tag+digest` | 4 | 4 | Always=4 | other=4 | default/autoheal-monitoring, default/explorer, korenet/autoheal-monitoring, +1 more |
| `blockchainmonitor@sha256:f7452f9466d7d9476b4006983c93e92464c09f3ccfc184d3f8882059496a242d` | `digest-only (tagless)` | 4 | 4 | Always=4 | other=4 | default/blockchainmonitor, korenet-copilot/mcp-blockchainmonitor, korenet/blockchainmonitor, +1 more |
| `kore-orchestrator@sha256:fd07f8188f5e352d7a0ecd7f45b9bc1cebcf353a6818e3a4c4b33fd6beccf639` | `digest-only (tagless)` | 4 | 15 | Always=2, IfNotPresent=2 | other=4 | default/kore-orch, default/korenet-koreorchestrator, default/koreorchestrator, +1 more |
| `korechain-api:77.7.7@sha256:46e3d2a881208e052195b530ceea5cf739579b9a09744e1373dfee1925001df4` | `tag+digest` | 4 | 6 | Always=1, IfNotPresent=3 | other=4 | default/korechain-rpc, default/koreinside, kip-system/korechain-api, +1 more |
| `korechain-listener:77.7.7@sha256:93ba095827a341717943f5d4c96e5f05949594df3b9070d67d042c3f6e952fda` | `tag+digest` | 4 | 4 | Always=2, IfNotPresent=2 | other=4 | default/korechain-listener, default/korenet-korechain-listener, korenet/korechain-listener, +1 more |
| `koreid@sha256:1b8823338a9c508bf1f99d1270b13e676521139b33896aaf3640cd33668025fc` | `digest-only (tagless)` | 4 | 7 | IfNotPresent=4 | other=4 | default/koreid, default/korenet-koreid, korenet/sn-core-koreid, +1 more |
| `korenet-api:20261224-main-lickfix1` | `mutable tag, no digest` | 4 | 7 | Always=2, IfNotPresent=2 | central-api-lick=4 | default/korenet-api, default/korenet-korenet-api, korenet/korenet-akskoreneet-korenet-api, +1 more |
| `korenet-api@sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` | `digest-only (tagless)` | 4 | 4 | Always=4 | bank-connector-bridge=2, korenet-api-base-dependent=2 | default/korenet-korenet-api-client, korenet/korenet-api-abnamro, korenet/korenet-api-client, +1 more |
| `korevalues:77.7.7@sha256:016c6ccf72ba9ea8e66281af855899b9000810bca051b4315ae1044f959262d9` | `tag+digest` | 4 | 4 | Always=2, IfNotPresent=2 | bank-connector-bridge=1, other=3 | bitcoin-core/korevalues, bitcoin-supersonic/korevalues, korenet-bridges/korevalues, +1 more |
| `mcp/lighthouse@sha256:6ada53d72ec1e2cc52aa800a02da007a18fd37216eca7eb7dc55d1818d52886e` | `digest-only (tagless)` | 4 | 4 | IfNotPresent=4 | other=4 | default/ethereum-beacon, ethereum-core/ethereum-core-2-beacon, ethereum-core/ethereum-core-beacon, +1 more |
| `omega777-api@sha256:f9aa6845c99671e52b71441fcadd2635c4d747825c9f354c4bc15de3b0dbc834` | `digest-only (tagless)` | 4 | 5 | Always=4 | other=4 | default/omega777-api, default/omega777-arbitrage-bot, default/omega777-liquidity-bot, +1 more |
| `quay.io/argoproj/argocd:v2.13.3` | `mutable tag, no digest` | 4 | 2 | Always=4 | other=4 | argocd/argocd-applicationset-controller, argocd/argocd-notifications-controller, argocd/argocd-repo-server, +1 more |
| `stripehook:77.7.7@sha256:298a183d044e78e8238d10e14ead5249224e05e2d01b6197ff81a13fcc78d182` | `tag+digest` | 4 | 6 | IfNotPresent=4 | bank-connector-bridge=1, other=3 | bitcoin-core/stripehook, bitcoin-supersonic/stripehook, korenet-bridges/stripehook, +1 more |
| `africa-dashboard:77.7.7@sha256:89800eb7e174437ce8bcc4d2c16c2626f818d94e17837610bf37cba520750c73` | `tag+digest` | 3 | 3 | Always=2, IfNotPresent=1 | other=3 | korenet/africa-dashboard, korenet/africa-dashboard-app, korenet/korenet-akskoreneet-africa-dashboard |
| `azureaifoundry:77.7.7@sha256:aab0ae1657f764f9991789d78f9dbef1ddfc6dc7180973c65e20c6c7dd1db537` | `tag+digest` | 3 | 3 | Always=3 | other=3 | default/korenet-azureaifoundry, korenet/azureaifoundry, korenet/korenet-akskoreneet-azureaifoundry |
| `controlcenter-frontend:77.7.7@sha256:0a4f05b2921279d97c2f82427a682becbfba0af1b288fa9bbca203f02a45f788` | `tag+digest` | 3 | 3 | Always=3 | bank-connector-bridge=3 | default/controlcenter-frontend, default/frontend-server, default/korenet-controlcenter-frontend |
| `credential-lifecycle@sha256:9b61fea92e5678671d83ba07c964cd60936df746ebb4891a43195513d76df2a8` | `digest-only (tagless)` | 3 | 3 | Always=3 | other=3 | korenet/credential-lifecycle-credential-lifecycle, korenet/korenet-akskoreneet-credential-lifecycle, korenet/korenet-akskoreneet-credential-lifecycle-credential-lifecycle |
| `escrow@sha256:c1814f433b1edcd8726be9a00217b59caba61fbe4e7789e7256e1b3d934f775c` | `digest-only (tagless)` | 3 | 21 | Always=3 | other=3 | default/korenet-escrow, korenet/escrow, korenet/korenet-akskoreneet-escrow |
| `integrations:77.7.7@sha256:c236cab6899e598e27427c85b438ed3d271ecc2783fc97f1171ec9a2b4b85f68` | `tag+digest` | 3 | 3 | Always=1, IfNotPresent=2 | other=3 | default/integrations, default/korenet-integrations, korenet/korenet-akskoreneet-integrations |
| `inward-confirmation-ingestor@sha256:3694111864e67137968aa196eca2efdb7172a6bf93e064d1747393925b7eb0db` | `digest-only (tagless)` | 3 | 4 | IfNotPresent=3 | other=3 | default/inward-confirmation-ingestor, default/schwab-inward-ingestor, korenet/schwab-inward-ingestor |
| `koreai-integration:77.7.7@sha256:1f2d63954d5767fdc4bd0d542552f9a848b72c22d4137e5410a0e3e1d945127a` | `tag+digest` | 3 | 3 | Always=2, IfNotPresent=1 | other=3 | default/koreai-integration, korenet/koreai-integration, korenet/korenet-akskoreneet-koreai-integration |
| `koreaudit:77.7.7@sha256:6eb4e44e2f5ef0e8affb3af2e0e537b348142b981a07b1e352f7ab2307c280b2` | `tag+digest` | 3 | 5 | Always=3 | other=3 | default/koreaudit, korenet/koreaudit, korenet/korenet-akskoreneet-koreaudit |
| `korecardorchestrator:77.7.7@sha256:0b70f1c7964616b29e62f997fe44617b98d517fb074b00ecd68ec4c4b10265f1` | `tag+digest` | 3 | 7 | Always=2, IfNotPresent=1 | other=3 | default/cardorchestrator, default/korecardorchestrator, korenet/korecardorchestrator |
| `koremesh:77.7.7@sha256:130f722452aef95e79a07f062ec1bfa94df96537fc3ddc02653568578b09380b` | `tag+digest` | 3 | 5 | Always=2, IfNotPresent=1 | other=3 | default/koremesh, korenet/koremesh, korenet/sn-core-koremesh |
| `korenet-api:20261221-sweeperfix` | `mutable tag, no digest` | 3 | 6 | Always=1, IfNotPresent=2 | central-api-lick=1, settlement-critical=2 | default/universal-settlement, korenet/korenet-umbrella-korenet-api, korenet/universal-settlement |
| `korenet/ethereum-geth@sha256:ab1df117d5f3ca7256f5bede7d82b70feb39df04d05d65354801d780d8bb8e4e` | `digest-only (tagless)` | 3 | 3 | IfNotPresent=3 | other=3 | default/ethereum-node, ethereum-core/ethereum-core, ethereum-core/ethereum-core-2 |
| `korenet/fabric-data@sha256:53709b141af3c6870d626a9557ed7e96e898b3d68fb1c85fe12aa118ada488e9` | `digest-only (tagless)` | 3 | 3 | Always=1, IfNotPresent=2 | other=3 | default/fabric-data, default/korenet-data, korenet/fabric-data |
| `korenet/korenet-infrastructure-fastapi:b97f23809940` | `mutable tag, no digest` | 3 | 2 | IfNotPresent=3 | other=3 | default/kapi-tzshim, default/rtgs-pasa-tzshim, korenet/korenet-infrastructure-fastapi |
| `korenet/sentinel-forceclear-engine:77.7.7@sha256:1fd5d43398f8fceb6315b227d2cdf9d4c7027513281369be6c5ce25071c0aa83` | `tag+digest` | 3 | 3 | IfNotPresent=3 | other=3 | default/sentinel-forceclear-engine, korenet/korenet-akskoreneet-sentinel-forceclear-engine, sentinel/sentinel-forceclear-engine |
| `korenet/sentinel-forceclear-service:77.7.7@sha256:c9ace81fe73c60065d438d74b6c3ce3fc23ecd1fecd3ff50152751ad51e675b3` | `tag+digest` | 3 | 3 | IfNotPresent=3 | other=3 | default/sentinel-forceclear-service, korenet/korenet-akskoreneet-sentinel-forceclear-service, sentinel/sentinel-forceclear-service |
| `korepulse@sha256:826ba1646e89da293c0863aa033eb100ab59a797e49d61ce637b0117568d3c4d` | `digest-only (tagless)` | 3 | 3 | Always=2, IfNotPresent=1 | other=3 | default/korenet-korepulse, korenet/korenet-akskoreneet-korepulse, korenet/korepulse |
| `korequantum@sha256:db6ccb07c712e2d1cf09a863d22a9bf06b5495d946d8e965542577519a4fb5a9` | `digest-only (tagless)` | 3 | 9 | Always=3 | other=3 | default/korequantum, korenet/korenet-akskoreneet-korequantum, korenet/korequantum |
| `koretradex@sha256:933754385c4618cdfca14955eb615f33f2a1a34d108f6b5584c65fbfdb656717` | `digest-only (tagless)` | 3 | 3 | Always=1, IfNotPresent=2 | other=3 | default/korenet-koretradex, default/koretradex, korenet/korenet-akskoreneet-koretradex |
| `monitoring@sha256:b327523af53e8c5c6b39c4f978a443f6d558713da6712a466ba4b5a0084ba856` | `digest-only (tagless)` | 3 | 3 | Always=2, IfNotPresent=1 | other=3 | default/monitoring, korenet/korenet-akskoreneet-monitoring, korenet/monitoring |
| `omegaprime@sha256:34bb273cd573474a46b84dc01c506280b81a95ecf0e1bc44a36a5336045e90fb` | `digest-only (tagless)` | 3 | 7 | Always=2, IfNotPresent=1 | other=3 | default/omegaprime, default/omegaprime-worker, korenet/sn-core-omegaprime |
| `onofframp@sha256:0fbcad34dda18b17e756b15eea9d0c3b2a182ee5eac6b654f643c817330ca272` | `digest-only (tagless)` | 3 | 3 | Always=2, IfNotPresent=1 | other=3 | default/korenet-onofframp, korenet/korenet-akskoreneet-onofframp, korenet/onofframp |
| `quantumhandshake:20261219-pq4` | `mutable tag, no digest` | 3 | 3 | Always=1, IfNotPresent=2 | other=3 | default/korenet-quantumhandshake, default/quantum-handshake, default/quantumhandshake |
| `sentinel-inbound-worker@sha256:ca0c47335030a4226fbe4bec76d661690d8a997da9a8914d1684f7bc9d76c098` | `digest-only (tagless)` | 3 | 5 | Always=2, IfNotPresent=1 | other=3 | default/sentinel-inbound-worker, korenet/korenet-akskoreneet-sentinel-inbound-worker, korenet/sentinel-inbound-worker |
| `watchdog@sha256:32d37d36fd86604e08dc9bec7599293c8ac6a0fc424b332e0234132c10675760` | `digest-only (tagless)` | 3 | 3 | Always=3 | other=3 | korenet/korenet-akskoreneet-watchdog, korenet/korenet-watchdog, korenet/watchdog |
| `african-ai-engine:77.7.7@sha256:6dab73a11c81d97f25d0363bd0da11aab29a29c11f1258aa99d05063f138a54e` | `tag+digest` | 2 | 2 | Always=2 | other=2 | default/alie, default/auth |
| `atomic-settlement-service:77.7.7@sha256:b08b9830e2dc3096497ca07f2c620e563bf7ed885e790467f050a6db20ce48ca` | `tag+digest` | 2 | 2 | Always=1, IfNotPresent=1 | settlement-critical=2 | default/korenet-atomic-settlement-service, korenet/korenet-akskoreneet-atomic-settlement-service |
| `atomic-swap:77.7.7@sha256:16b7dab10031ec9972179d4d5ef38ec162995220f3e59fe44625e959947035ce` | `tag+digest` | 2 | 3 | Always=2 | other=1, settlement-critical=1 | default/atomicswap, korenet/korenet-akskoreneet-atomic-settlement |
| `bank-agent-node:77.7.7@sha256:39dbb3a16987aa7e2aba0f35b58b5ee296f4a3fb889819cfdb6bdebf0a992507` | `tag+digest` | 2 | 2 | IfNotPresent=2 | bank-connector-bridge=2 | default/adcb-agent-node, default/bangladesh-bank-agent-node |
| `bank-dashboard@sha256:d2011ae7f2024bfeeab8eea7849f40fb19cdd8932a35967c600dec3bc61a3eaf` | `digest-only (tagless)` | 2 | 2 | Always=2 | bank-connector-bridge=2 | default/bank-dashboard, korenet/bank-dashboard |
| `bank-ledger-sync:77.7.7@sha256:666d7444fb8a8ccf92bab8b3c9105b366cacca77daf8f3d6bbbd0352e6fbde25` | `tag+digest` | 2 | 2 | IfNotPresent=2 | bank-connector-bridge=2 | default/adcb-ledger-sync-worker, default/bangladesh-bank-ledger-sync-worker |
| `bank-onboarding:77.7.7@sha256:d8180591450a43d18bf753bd638f778cb4db444b628126836ac5190facaca5d8` | `tag+digest` | 2 | 4 | Always=2 | bank-connector-bridge=2 | default/bank-onboarding, korenet/bank-onboarding |
| `banking-module:77.7.7@sha256:519401a92cba057d64418f2b5aff8cdfc6d25f232159aa7c3be8b5b0752edaa6` | `tag+digest` | 2 | 4 | Always=2 | bank-connector-bridge=2 | default/banking-module, korenet/banking-module |
| `banking-portal@sha256:f93645d1690f8e94e2a09d062d25fd019949318f01760e17b2466e1ebd9e0fe3` | `digest-only (tagless)` | 2 | 11 | Always=2 | bank-connector-bridge=2 | default/banking, korenet/korenet-akskoreneet-banking |
| `benjii-prime@sha256:c263261c4d15c50ff0bff39982dd4e23129c5892129d80fed4e9de13cb679ae6` | `digest-only (tagless)` | 2 | 4 | IfNotPresent=2 | other=2 | korenet/sn-ai-benjii-mirror, korenet/sn-ai-benjii-prime |
| `bryan-module@sha256:d83e273ffd34600d2068d2cb7222e66846edc8875a5cbeb26b19f65ae74676b2` | `digest-only (tagless)` | 2 | 4 | Always=2 | other=2 | korenet-life/bryan-module, korenet/bryan-module |
| `command-dashboard@sha256:29d97d0931ed81a9eb127f858834caab926333d229c15cd54eae0c616f56ff9e` | `digest-only (tagless)` | 2 | 4 | Always=2 | other=2 | default/command-dashboard, korenet/command-dashboard |
| `crm-portal:20261221-crmcontacts-fix` | `mutable tag, no digest` | 2 | 4 | Always=2 | other=2 | default/crm-portal, default/crm-portal-k777 |
| `dex-dashboard@sha256:a2ce2f82ddc87beacbac003287c445ddbf5b9af101fa8720bf5f6556823cfa2e` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | korenet/dex-dashboard, korenet/dex2 |
| `elite-bank@sha256:2e4387968c04327b3fdb6475bcb61500524e27323f2882952f9529f4471eeee4` | `digest-only (tagless)` | 2 | 4 | Always=2 | bank-connector-bridge=2 | korenet/elite-bank, korenet/korenet-akskoreneet-elite-bank |
| `eternal-dragon:77.7.7@sha256:3b508ca36d0732363819d5622513051919aef3e5fff67a4f0fddf82d92ab55ef` | `tag+digest` | 2 | 3 | Always=1, IfNotPresent=1 | other=2 | default/eternal-dragon, kore-continuity/eternal-dragon |
| `eternal-gateway@sha256:7746c860aa0ea989570ca1016da5052037095b53c8f9a92023a5001a1e54e42e` | `digest-only (tagless)` | 2 | 4 | Always=2 | other=2 | kore-gateway/eternal-gateway, korenet/eternal-gateway |
| `extensions:77.7.7@sha256:cb6fb481818c4f18b0cc855a4bca5cc511e3fc0a597f8be6d706223b93dc1e6e` | `tag+digest` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/korenet-extensions, korenet/korenet-akskoreneet-extensions |
| `fastpass@sha256:54e87aa87c0cec15d5d5f3ff26ff266753166056bd11df4c222a77b314ac0288` | `digest-only (tagless)` | 2 | 6 | Always=2 | other=1, settlement-critical=1 | kore-settlement/fastpass, korenet/fastpass |
| `financialdataproviders:77.7.7@sha256:e7b9cc500e226a6143f27e7142c4841bd49b3eee5557255bc1f7ad28935c0840` | `tag+digest` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/financialdataproviders, korenet/korenet-akskoreneet-financialdataproviders |
| `genesisblock07@sha256:d9129e2b4c0d1a1dcd48a3260c0e3b8b69dfabe5de598f004c5ba51be939677a` | `digest-only (tagless)` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/genesisblock07, korenet/korenet-akskoreneet-genesisblock07 |
| `globalmesh:77.7.7@sha256:451243ac0c0501816934022d36fd3dfbf2dccdd68f58a3f3810f95e728b08e07` | `tag+digest` | 2 | 2 | IfNotPresent=2 | other=2 | default/globalmesh, default/korenet-globalmesh |
| `gssc:77.7.7@sha256:2a6b763d5669369e6a9bde8bef50bdbbea5b02571a4ea47e1551a2a50356d8d9` | `tag+digest` | 2 | 2 | Always=2 | other=2 | default/korenet-gssc, korenet/korenet-akskoreneet-gssc |
| `hashicorp/http-echo:alpine` | `mutable tag, no digest` | 2 | 2 | IfNotPresent=2 | other=2 | default/common-fabric, default/isdo |
| `ifich:77.7.7@sha256:f8b28e38ed0c3bee0893ca3d683851b90c7d7fc172e4ccc782d4ed36812414d0` | `tag+digest` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/ifich, korenet/korenet-akskoreneet-ifich |
| `inspectorgadget:77.7.7@sha256:101ba3861d28fce1fa571e1209a0a2bf7f4ec6cf2ded8f2a9b50088b48b4c1bc` | `tag+digest` | 2 | 6 | IfNotPresent=2 | other=2 | default/inspectorgadget, korenet/sn-ai-inspector-gadget |
| `kalef@sha256:2d0ab0e79f85ebb8073d8d12aba6b2f097b58d52cbc74e9fcc12adf3a1287f88` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | default/kalef, default/kalef-worker |
| `kesf:77.7.7@sha256:217490f6220c866a0fd8fb6a30d1aa4df6b5af4c337d9d7bfaa1ba943e15246c` | `tag+digest` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/kesf, korenet/korenet-akskoreneet-kesf |
| `kore-aegis@sha256:ddff312a5774cce357d42284dade300c5ea40c9143d18d3adf1a8261985ad4bf` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | default/kore-aegis, korenet/korenet-akskoreneet-aegis |
| `kore-reconcile:77.7.7@sha256:69b4ef9e138ea6260b34ac2e00c59ea54e2483c5bf9a092987f811b030a26498` | `tag+digest` | 2 | 2 | Always=2 | other=2 | default/http-stub, default/korenet-kore-reconcile |
| `korecard@sha256:5a11bdff60664ee43c1d65f04534f684c5ed1d38d7c45d416f6e8438dc212691` | `digest-only (tagless)` | 2 | 17 | Always=1, IfNotPresent=1 | other=2 | default/korecard, korenet/korenet-akskoreneet-korecard |
| `korechain-api@sha256:1265ae28185f05e83050c888908d74c14a8b991bf2e4eb14653c797f4ade1c79` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | korenet/korechain-api, korenet/korenet-akskoreneet-korechain-api |
| `korenet-api:20261201-282d5a977e` | `mutable tag, no digest` | 2 | 2 | Always=2 | korenet-api-base-dependent=2 | korenet/korenet-akskoreneet-korevault-api, korenet/korenet-akskoreneet-korevault-worker |
| `korenet-api:77.7.7@sha256:500a5cd463150922cc661fd39f44c02139c5bd9925153754f8f026562688bc92` | `tag+digest` | 2 | 2 | Always=2 | korenet-api-base-dependent=2 | korenet/korenet-akskoreneet-cardcorrespondence, korenet/korenet-akskoreneet-korevirtualcardmanager |
| `korenet-ledgertruth@sha256:615626486a1dda8af22884cbce9e41d4075bfcfd616039bd7b9dee5ef354e6a3` | `digest-only (tagless)` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/korenet-ledgertruth, korenet/korenet-akskoreneet-ledger-truth |
| `korenet-lick:77.7.7@sha256:6ca0fdd25e220f05ab0315a16b20438e5870baa029ecf91c189ccbca9b4f8467` | `tag+digest` | 2 | 2 | IfNotPresent=2 | central-api-lick=2 | default/lick, default/lickcli |
| `korenet-monetary-v2-evidence@sha256:86b2343b5db976bda1f5b9ee85f7a0fda3475ee5662d57e5c7bc267c8bef6d5c` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | korenet/korenet-akskoreneet-monetary-v2-evidence, korenet/monetary-v2-evidence |
| `korenet-msteams@sha256:1e523d7c87f109c2d65911905dc564c3bade24eb557d4e7ab9a2b8e6e051a1f9` | `digest-only (tagless)` | 2 | 3 | Always=2 | other=2 | default/korenet-korenet-msteams, korenet/korenet-akskoreneet-korenet-msteams |
| `korenet/cryptohostservice@sha256:a32acfa17f0c0989f2715de265ca7162cee7de8145f04ebcec375829f22825ad` | `digest-only (tagless)` | 2 | 3 | Always=2 | other=2 | korenet/korenet-akskoreneet-cryptohost, korenet/korenet-akskoreneet-cryptohostservice |
| `korenet/kcm1-frontend@sha256:cbf979ca1de4dbf8a7f56b457937ec610ee237d85b24c76c88270340b5520067` | `digest-only (tagless)` | 2 | 4 | IfNotPresent=2 | other=2 | default/kcm1-frontend, default/kcm1-frontend-k777 |
| `korenet/kore-jpm-liquidity-turbine:77.7.7@sha256:8fcffe5eed794b93a68d27e71093caf32f88209846db6ae415e9fd578cef51ed` | `tag+digest` | 2 | 6 | Always=1, IfNotPresent=1 | bank-connector-bridge=2 | default/kore-jpm-liquidity-turbine, korenet/kore-jpm-liquidity-turbine |
| `korenet/korevaultdao@sha256:c304538351accc04d5af1164098886688f443ecb3ff6fb42c9fc5e2140e34a8b` | `digest-only (tagless)` | 2 | 2 | IfNotPresent=2 | bank-connector-bridge=2 | default/korenet-korevaultdao, default/korevaultdao |
| `korenet/microsoftfabric-integration@sha256:4ba6376fb2989ede7354f04744a157043ab7bfd83acab51b6a88604aed4ee2df` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | korenet/korenet-akskoreneet-microsoftfabric-integration, korenet/microsoftfabric-integration |
| `korenet/migration-runner@sha256:63d9f8cb0338f6425bc59f447928747212afd50e95e8d3445b01c027052e6278` | `digest-only (tagless)` | 2 | 1 | Always=1, IfNotPresent=1 | other=2 | default/migration-runner, korenet/korenet-akskoreneet-migration-runner |
| `korenet/rtn-service@sha256:59a7c7396aa31c2eef9946d8070349570809f6add7a34711590e792de12074ae` | `digest-only (tagless)` | 2 | 3 | Always=1, IfNotPresent=1 | other=2 | korenet/rtn-ack-watcher, korenet/rtn-service |
| `korenet/sa-payment-visibility@sha256:bb6b67496556f12bb91e4ab2f37ed19ec7d68d41636ba55790e7bacaf52ebc0b` | `digest-only (tagless)` | 2 | 12 | IfNotPresent=2 | other=2 | default/korenet-sa-payment-visibility, default/sa-payment-visibility |
| `korenet/sentinel/api@sha256:378b5650637689f2abba8aa1769742f5be00a0680ae4ec62171e589fcffb4d4b` | `digest-only (tagless)` | 2 | 3 | Always=2 | other=2 | default/korenet-sentinel, default/sentinel-api |
| `korenow@sha256:bbea395394a5ca461040a340755fd2de821da0b1352538ba1cc2f27021bbd983` | `digest-only (tagless)` | 2 | 6 | Always=1, IfNotPresent=1 | other=2 | default/korenow, korenow/korenow |
| `koreorchestrator@sha256:e35b52421903af0a1f8fbd4ad16eb7b164421fe867fdcb2b460c31d693e07b0e` | `digest-only (tagless)` | 2 | 4 | Always=2 | other=2 | korenet/korenet-akskoreneet-koreorchestrator, korenet/koreorchestrator |
| `koresafe:77.7.7@sha256:aad583eb2e7de8c732278191fe53f656af91a1cfc0e9eaae6c3361388d58eb3f` | `tag+digest` | 2 | 3 | Always=1, IfNotPresent=1 | other=2 | default/koresafe, koresafe-wallets/koresafe-wallet-service |
| `kors-golive@sha256:b2d9e15bdd966b6f6b6a9e5ddb23c4e3b4a541b338ed23976279c8f4c199ce90` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | default/kors-golive, korenet/kors-golive |
| `ksscp-functions@sha256:35f9d5beeb1cbdc6c2000004154d4065678637d9049a61406f2333a298bc26af` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | default/ksscp-functions, korenet/ksscp-functions |
| `ksscp-sidecar@sha256:cee469df6d5e03ddc1f18d51e6394f0fea10d77ca2efc748a76d366903f9dfee` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | default/ksscp-sidecar, korenet/ksscp-sidecar |
| `laura-module@sha256:1a95f5725b204c67bab532a2543ba8a0950a4d86f6d65839e903e7d4d967fe37` | `digest-only (tagless)` | 2 | 4 | Always=2 | other=2 | korenet-life/laura-module, korenet/laura-module |
| `lick@sha256:dbb77aae047f0f97a30bf642caa19214a607448555c68b25b352074bb4aa8135` | `digest-only (tagless)` | 2 | 2 | Always=2 | central-api-lick=2 | korenet/korenet-akskoreneet-lick, korenet/lick |
| `life-orchestrator@sha256:62d6254563880c1578da44fa3f6331af32e0a77251f35e145a53f190f14659f0` | `digest-only (tagless)` | 2 | 4 | Always=2 | other=2 | korenet-life/life-orchestrator, korenet/life-orchestrator |
| `liquiditycard@sha256:a3360712e545d565947a1ea7fb9f551935de634a95fba52eda568f21087c3473` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | korenet/korenet-akskoreneet-liquiditycard, korenet/liquiditycard |
| `mcp/sql@sha256:c49194309e224c2aa86dc3a10308171264a2f74e8ba5574396e2bea25d38a7dc` | `digest-only (tagless)` | 2 | 4 | Always=2 | other=2 | korenet-copilot/mcp-sql, korenet-copilot/mcp-sql-crm |
| `mcr.microsoft.com/oss/v2/kubernetes/autoscaler/cluster-proportional-autoscaler:v1.9.0-32` | `mutable tag, no digest` | 2 | 2 | IfNotPresent=2 | other=2 | kube-system/coredns-autoscaler, kube-system/konnectivity-agent-autoscaler |
| `messagingrail-adapters@sha256:40d3c6111a81da770c02ab6fbe8c65e69de0f3fd13f855f90aefa9e8a1072a87` | `digest-only (tagless)` | 2 | 2 | Always=1, IfNotPresent=1 | bank-connector-bridge=2 | default/messagingrail-adapters, korenet/korenet-akskoreneet-messagingrail-adapters |
| `moneysupply@sha256:b0353dcc71edb03aa5f482396b5d8eb8ce3e86eba7a1b253afdcb198246eaed0` | `digest-only (tagless)` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/moneysupply, korenet/korenet-akskoreneet-moneysupply |
| `network-token-service@sha256:e20b825c21f8692976676361e381cb57ccbf15843e5dcbb48ac92c3f7867d3f1` | `digest-only (tagless)` | 2 | 4 | Always=2 | other=2 | default/network-token-service, korenet/korenet-akskoreneet-network-token-service |
| `nginxinc/nginx-unprivileged:1.27-alpine` | `mutable tag, no digest` | 2 | 4 | IfNotPresent=2 | other=2 | default/benjii-install, korenet-public/public-sites |
| `nodedesk@sha256:16d85f62d51e6d6db4b90c0eec617925395abfac6f2854bed8610cc89801dc20` | `digest-only (tagless)` | 2 | 3 | IfNotPresent=2 | other=2 | default/nodedesk, korenet/nodedesk |
| `one-korenet@sha256:993137386fe74b62f7f2f679a75509ab3821effbeeb35bf835499edf7b32c9f8` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | korenet/korenet-akskoreneet-one-korenet, korenet/one-korenet |
| `paylocksx:77.7.7@sha256:75fe57360df0608f72ccf176227b93a52245f84158c74b5b2547a95bfb4247be` | `tag+digest` | 2 | 2 | IfNotPresent=2 | other=2 | default/paylocksx, default/paylockx-monitor |
| `paylocksx@sha256:ebdce9f7dd485a502197cc95da30f5f06d076f63206b1abeb1ba36dc2a044b9e` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | korenet/korenet-akskoreneet-paylocksx, korenet/korenet-akskoreneet-paylockx-monitor |
| `payment-confirmation-fabric@sha256:dfcfba3e889e1e9573f645799c7a683e117d6e60a15adff17bf2d4c8e7258739` | `digest-only (tagless)` | 2 | 5 | IfNotPresent=2 | other=2 | default/payment-confirmation-fabric, korenet/sn-settle-pcf |
| `paymentreconciliation@sha256:438fca369b841d3114f1adff5ed08a1a5d4abad20e40a31546709f6e7fc225f7` | `digest-only (tagless)` | 2 | 3 | Always=1, IfNotPresent=1 | other=2 | default/korenet-paymentreconciliation, korenet/pay-recon |
| `prometheus@sha256:53a3a49d27affbef68e991266533f13cd15f299e32c374f7c26613027f64a9ba` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | korenet/korenet-akskoreneet-prometheus, korenet/prometheus |
| `satellitemesh:77.7.7@sha256:c12c7a46b4750773a9a663b481ab7e1f8252871bbae68a8bf3fb5e2a4b8849cf` | `tag+digest` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/satellitemesh, korenet/korenet-akskoreneet-satellitemesh |
| `sentinel-omniview:77.7.7@sha256:9d6a6cab12471e83d502b13c79c2665cdee36675b0c5d4e5ad59ccd7d91630cc` | `tag+digest` | 2 | 4 | IfNotPresent=2 | other=2 | default/sentinel-omniview, korenet/sentinel-omniview |
| `sentinel:77.7.7@sha256:56e9577239b94349869d4cd3e998ce5224449c440fc9130332d9543fbfff6841` | `tag+digest` | 2 | 4 | IfNotPresent=2 | other=2 | default/sentinel, korenet/sn-core-sentinel |
| `stablecoin@sha256:964fcffd33860401df20a2279704ec0f56d16f3a252016462ba5b307d2ede77c` | `digest-only (tagless)` | 2 | 2 | IfNotPresent=2 | other=2 | default/korenet-stablecoin, default/stablecoin |
| `superadmin-dashboard@sha256:e175d01761ff974a27f38ecd6e0602701d5251b40f3f5876927ee68d5e74a2d4` | `digest-only (tagless)` | 2 | 4 | Always=2 | other=2 | default/korenet-superadmin-dashboard, korenet/korenet-akskoreneet-superadmin-dashboard |
| `tenant-platform@sha256:441bf2113618eb6d34ec5ad56d16ea563ad19a710502d6223fb8881ea96c8640` | `digest-only (tagless)` | 2 | 5 | IfNotPresent=2 | other=2 | default/tenant-identity, default/tenant-platform |
| `togglemanagement@sha256:6c3fef22dad869158e1d2e6568dabc5fe78f4a0067085e95b82d1d335372e38c` | `digest-only (tagless)` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/korenet-togglemanagement, default/togglemanagement |
| `treasury-assert:77.7.9-treasuryassert-fix` | `mutable tag, no digest` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/korenet-treasury-assert, korenet/korenet-akskoreneet-treasury-assert |
| `treasury-dashboard-build@sha256:69b276972a3b01ce718be94e152ef9dbd3cc3eec57c0ebf76d1494962baa0b41` | `digest-only (tagless)` | 2 | 2 | Always=2 | other=2 | korenet/korenet-akskoreneet-treasury-dashboard-build, korenet/treasury-dashboard-build |
| `ual:77.7.7@sha256:6c824d86d469abd938d249b0a340bbc2af5a8bd294742704586d18a95085d1f2` | `tag+digest` | 2 | 2 | Always=2 | other=2 | korenet/korenet-akskoreneet-ual, korenet/ual |
| `uma@sha256:a94aa535b16d814f326ca317e78567c29dd3753611db3f443d16a0a48c33444e` | `digest-only (tagless)` | 2 | 3 | IfNotPresent=2 | other=2 | default/uma, korenet/uma |
| `validation:77.7.7@sha256:3aab0328a948c63d4c45ca33640733e8790448ddfce3dc490ae9befb30e0b4b3` | `tag+digest` | 2 | 2 | Always=1, IfNotPresent=1 | other=2 | default/validation, korenet/korenet-akskoreneet-validation |
| `vault-dashboard@sha256:70a1b305afc597cb6410afb45e72c527f73ca18fd081906755c4e839a1b42e8e` | `digest-only (tagless)` | 2 | 4 | Always=1, IfNotPresent=1 | other=2 | default/vault-dashboard, korenet/sn-treasury-korevaults |
| `vectormesh@sha256:0efa62241e6aafa3851550ed1a85cac2333f183cd4082126b06c3c9150ff47d8` | `digest-only (tagless)` | 2 | 3 | Always=1, IfNotPresent=1 | other=2 | korenet-copilot/mcp-vectormesh, korenet/sn-ai-vectormesh |
| `acb-module@sha256:dda10870f88d38ac884c255acd5140e72067a2b5c6aed6d6c9f30f4ca366ff28` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-life/acb-module |
| `accounts-orchestrator:77.7.7@sha256:76df803e780fd3a184d5aab7484c485e8295b300591aa75b27d22dc05816927f` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-accounts-orchestrator |
| `acquisition-bond:77.7.7@sha256:37a2315ad87fc131a7f3e33fb71511bf7b719aff650179c9710a5829e45a9f78` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/acquisition-bond |
| `afra-module@sha256:56f821b142bccd81e2bed0783ec1aa47080b48c8167e8fef097fbf070bf53b0a` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-life/afra-module |
| `aile-dashboard:77.7.7@sha256:2c508da8c6e12b1923265673ef783e6432cbc2018f20724e5335189c93e223e1` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/aile-dashboard |
| `apex-elite-console:77.7.7@sha256:10c3085df2538cfc4128e5b4b6993a2a730d0b906c104eeab40c5d4289c10c33` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/apex-elite-console |
| `apikoremesh:77.7.7@sha256:295782e542e7cf74706e58b9b42b91cc44492de56542a939d051376dea3374a3` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/apikoremesh |
| `approved-payments:77.7.7@sha256:f9d99c727b802489fe25913ab818d72815c0a6c6d82bfd75e3eabccfdb0aed17` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/approved-payments |
| `arena:77.7.7@sha256:ef539a56cdf59803927fbb6097481934ef80c09154d92e3afcb4dfac458327cf` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/arena |
| `arming-control-plane@sha256:25bc68e904f7a222d1be1e7459737bc3cd01038a75dd94b8f4ab5cd1cbbf1083` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/arming-control-plane |
| `atomic-settlement:77.7.7@sha256:b9fd48a6909a37368c4df68d4447bf6ef8be2b6c0ee7ebc76524a67cb53800cd` | `tag+digest` | 1 | 1 | IfNotPresent=1 | settlement-critical=1 | default/atomic-settlement |
| `auth-dashboard:77.7.7@sha256:edec7304c805efb5fea017ea65c9223d427b8005a94fc611be7d137b0f74a4ea` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/auth-dashboard |
| `autoheal-controller@sha256:049ec557def397e7bf830ce1943efe2c9a34fb9a66b8cab7e2cb9e73d1f6cee5` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-autoheal/autoheal-controller |
| `azure-event-grid-integration:77.7.7@sha256:141c185c58289bfb906c13d0beb72efec5e6346ac3a7b92fb46a3de61d4eaca2` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/azure-eventgrid-integration |
| `bank-acceptance-fabric:77.7.7@sha256:233d473af2ca444841610122bd7479714c0e048f77a2ff38c84d146bc7b40d86` | `tag+digest` | 1 | 2 | IfNotPresent=1 | bank-connector-bridge=1 | default/bank-acceptance-fabric |
| `bank-acceptance-factory@sha256:863b36df0f68faa56e5c95b077347e9f2616db6bd62bb6373e95de418acd95dc` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | bank-connector-bridge=1 | default/bank-acceptance-factory |
| `bank-agent-node@sha256:e0aa4cf243df7728d1f93f64067cb6ed9d5230ed2c135b51901d201f361436f6` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | korenet/dispatch-replay |
| `bank-core-gateway@sha256:7445a6bd099aa757b6130d2690910a55416e2db1db2da02e01e3fcc22e7a96d3` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | bank-connector-bridge=1 | default/bank-core-gateway |
| `bank-node@sha256:0dc5fa960a26a7b30062076edb0d0d4027e30d8d6e3271551dd79fa25f757cd4` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | korenet/bank-node |
| `bank-proxy@sha256:4914a8031767c7f4924cb4ade219ac9a2906b18f988f833426337f41175d1c02` | `digest-only (tagless)` | 1 | 2 | Always=1 | bank-connector-bridge=1 | korenet/bank-proxy |
| `banks:77.7.7@sha256:6712d1560b3a8796a204a6f9a0235568a8942c5b535442e41604b197acaf4aeb` | `tag+digest` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/korenet-banks |
| `benjii-allocation:77.7.7@sha256:6947581287038026ae81e98be5cf1e95247ecf536b07d6763726ec29eb04bd42` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-benjii-allocation |
| `benjii-commandcenter:77.7.7@sha256:ded3159f207eb27b89af1ab32e322d2777330f881633a3216f4b34425138a2d7` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-benjii-commandcenter |
| `benjii-controlplane:77.7.7@sha256:9d18d9b21c710caeb781ab9ef8b0ef09423a1f869870b1a7ce044a7d4a800ba9` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/benjii-controlplane |
| `benjii-dashboard:77.7.7@sha256:41a0333f35ac9c04f3d1d67d26225c6a59aa3c7a649414e11464bf38c8457f84` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/benjii-dashboard |
| `benjii-prime:77.7.7@sha256:8574c4330ed1ef9588f4e99a9cdcb8d8e4ddf70e48c616fd168f725117f3c1cf` | `tag+digest` | 1 | 1 | Always=1 | other=1 | benjii-prime-staging/benjii-prime |
| `benjii:77.7.7@sha256:57263e8bc3a5b49625b1239d11b359635b62101914a1b2858de03f1bfe2d0692` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-benjii-frontend |
| `binance@sha256:7100c68d99ce2de618ee62ba189946e48f0eb7c18b2956ee0ae7bb34cff5cce2` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | default/korenet-binance |
| `bitcoin-node:77.7.7@sha256:746e9f0781150d580c09ad64fd3d0b9139b17eea29bf8be8c9dbf42386eb2d2b` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/btc-rpc |
| `bitcoin-service:77.7.7@sha256:d22859a0816c11b84b44a19fd89f6f876b96640d872958577a6db8b115385c59` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/bitcoin-service |
| `bitcoinservice:77.7.7@sha256:7b65cfa8370aedb94657d8ae1c6463272649b34ac71d92611d5598903f9c6c10` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/bitcoinservice |
| `bitcoinservice@sha256:663cae67d2e2c8120c0afa4c6c18bb1ce016e7f4e225e2bfe30c824ad9a996aa` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-bitcoinservice |
| `block07-module@sha256:b6e3482e54eaecab29a9a6dec3b7976efebff235586c8e7fa4aff5d49128aed7` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-life/block07-module |
| `blockchain-monitor@sha256:a3a69b54e8466536996846e324fc48c3e53e72fc4d3eec33e2b8d99c0abcebd3` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/blockchain-monitor-grpc |
| `blockscout/blockscout:6.10.1` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/korenet-akskoreneet-korechain-blockscout-backend |
| `bridge-bsc-polygon:7.7.8-sqlcutover` | `mutable tag, no digest` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet/bridge-bsc-polygon |
| `bridge-bsc-polygon@sha256:91c74ce4e0722e17e1a5bad75d397209df3eeafcd781fe833bcfcb6fcafc6a84` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet/korenet-akskoreneet-bridge-bsc-polygon |
| `bridgedeployment@sha256:9b09acf317157653288ebb4c4600370e9c6914f1ad8be17cfe3de410a6b6dde5` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | default/korenet-bridge-deployment |
| `business-suite-api:77.7.7@sha256:2c0d84bb2bf3833809fc29d5b41c739acff381b96b75a9d46e017f42e82c184b` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/business-suite-api |
| `business-suite-portal:77.7.7@sha256:45f22fb5fc46fad4f68af556e061e4ef6935872f4123309af616335386582c45` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/business-suite-portal |
| `card-correspondence:77.7.7@sha256:dc2f19ab4f433ed3409150db305238e86748b59d72d6bb2a132e357ccb79c271` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/cardcorrespondence |
| `card-processor:77.7.7@sha256:9192e08916b3c07b619a5e40c98810b79ab384a262196de6a8059d310e608335` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/card-processor |
| `card-token-vault:77.7.7@sha256:3ba67b9715ad66ff3910e18ed45f99d74c051a1d2b8fc515e45e2d9d9a608210` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/card-token-vault |
| `cardprocessor:77.7.7@sha256:a987867ac01f5a98439397b1a5f033ddd539922babe8fc9a9630b2cdec10d6ca` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/cardprocessor |
| `central-orchestration@sha256:aad49011c671dec887cc5d559f869df4ee4087fc4c9402a611adb1a5c5e5739b` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-central-orchestration |
| `chaindeployment@sha256:32a571b97ced827f5a6ba05b61e19268ca1bd5e90bb5fd64815678e2c694403d` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-chain-deployment |
| `chat-gateway:77.7.7@sha256:695f3838d9235bdcd8b0a9f3bb8e4fc79719a6cae1f8a9de5d64247f14d7f31f` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | korenet-copilot/chat-gateway |
| `continental-bridge@sha256:caf26a64bdc9d623cd0c2c01c587c78299f57ecfc2b4570fc478b2d8aade70dc` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | bank-connector-bridge=1 | default/continental-bridge |
| `controlcenter:77.7.7@sha256:f46135337f9c94d2c46ea00bdc965f6bb20a8b69c698cd4e6af7679a852c8da2` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/controlcenter |
| `coordinator@sha256:730fa3c7ce1e14b41de6e4d89b37dfe34f1504b81fc2eaecf5f1931c9a36c89a` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-coordinator |
| `corridormanagement:77.7.7@sha256:4e9d877e208f3c2c9a04a8160aef6916784916f96ce811069273685093d50626` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-corridor-management |
| `credential-lifecycle:77.7.7@sha256:345457777e99e3bb7cafadc684cbef7da1fe1f9f181197c0dd4fe89efb96a08f` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/credential-lifecycle |
| `cryptohost-service:77.7.7@sha256:5b072fc58aeb44547847a0ca50b69c5ae0c4b6d2c5dcbc81f06669afbd61035a` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/cryptohost-cryptohost-service |
| `cryptohost-service@sha256:1b3dc0606b1ceaf9c29e8cb8a36add632e3f94483213b08948df2f902664e445` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-cryptohost-service |
| `cryptohost:77.7.7@sha256:c1a572c9a1dcf90c1cbba6c1aa4318478535d63585cc94e4cbe8368a6dbddcf8` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/korenet-cryptohost |
| `cryptohostservice.module@sha256:5b072fc58aeb44547847a0ca50b69c5ae0c4b6d2c5dcbc81f06669afbd61035a` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/cryptohostservice-module |
| `cryptohostservice@sha256:c32b11f7f397945c99fbf672001a4ff825a08378bf3b00a2169ab79b5540d553` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/cryptohostservice |
| `customer-portal:77.7.7@sha256:c85c46775352f0bdad64e051b9b30b501654ee77e01abbb082546f062e5a8ecf` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/customer-portal |
| `deploymentorchestrator@sha256:1d74806814222dd2c604b947249ddc06afd8e4a0e255b6c9ef186d078e775c90` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-deployment-orchestrator |
| `devinai-integration:77.7.7@sha256:537fc3528a0bf74a11ae067a44a02ed293116c06cb27eb2dcf6e5f4a4f69caff` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/devinai-integration |
| `dex-dashboard:77.7.7@sha256:428eeecac2db1b475c9287527f4519d6e4a6295ad572a2b6aa164660cb13e317` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/dex-dashboard |
| `docker.io/kubernetesui/dashboard-api:1.10.1` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kubernetes-dashboard/kubernetes-dashboard-api |
| `docker.io/kubernetesui/dashboard-auth:1.2.2` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kubernetes-dashboard/kubernetes-dashboard-auth |
| `docker.io/kubernetesui/dashboard-metrics-scraper:1.2.1` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kubernetes-dashboard/kubernetes-dashboard-metrics-scraper |
| `docker.io/kubernetesui/dashboard-web:1.6.0` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kubernetes-dashboard/kubernetes-dashboard-web |
| `dragon-crown-backend:77.7.7@sha256:76913cf54e476d53d38e46a18bc70cd8a25814325a1e681a78ca8709e528b0c9` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | dragon-crown/dragon-crown-backend |
| `dragon-crown-frontend:77.7.7@sha256:f7aaede910c007439c5905212f8ec6ab713beb8b449d86f6150825f03d21bfcd` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | dragon-crown/dragon-crown-frontend |
| `dream@sha256:efc2bf9af9b3376772eb0f6e6c01fb673a773411ae9195443442619874b5c48d` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-dream |
| `economic-brain@sha256:9d4341819a5ebc7b9638de2be22503b5b04344da4e197e24b02997ce7593b25e` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-economic-brain |
| `education-module@sha256:4657452f73d0b7807d855a7e3db06e742d5ab58f8f7e9f7222b7b2f5b847a42c` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-life/education-module |
| `email-service:77.7.7@sha256:e284964f21755ee572f0333648c863f828a9b15f2b12fcb08a9fcd1a66349a3a` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/email-service |
| `emperor-satoshi@sha256:1a6b2b3feb02f8d108bd0823ad0824894772ed42d809b94cd00d2afb77269025` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/emperor-satoshi |
| `enterprise-orchestration:77.7.7@sha256:286e3781a9a6a3153160320f93bbf9a0ec9301b451a6e17cf696bfdfe3907be8` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-enterprise-orchestration |
| `enterprise-orchestration@sha256:e88861e878c93da88d6932e1cdd3a9ea686a9ac9364d264ca4babae7241b3cf9` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/enterprise-orchestration |
| `escrow-webhook:77.7.7@sha256:a3af2183de92ee5336831c0384488f11fbeedede45713f7da300a2f1b4a30a3a` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/escrow-webhook |
| `eternal-dragon@sha256:3b508ca36d0732363819d5622513051919aef3e5fff67a4f0fddf82d92ab55ef` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/eternal-dragon |
| `event-compliance-monitor@sha256:e637eba89f1c198c27ff056f35d7758336d4120124d99d8dd6747b434c7d04a9` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/event-compliance-monitor |
| `exchange-dashboard:77.7.7@sha256:31939db9eff7e9a5f153072e0ad9255cb5dd5c5c253a88ee0e30553cb0639058` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/exchange-dashboard |
| `extensions@sha256:b18558224b4d2101fee9ae7ee69ce35b56bee300e4429ecbed4c876cc6f59ede` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet/extensions |
| `external-integrations-diagnostics:77.7.7@sha256:b7ddb1015c60e83825e630aee12d2243b5681f4491cd9efbc829839dad71abe6` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/external-integrations-diagnostics |
| `external-integrations:77.7.7@sha256:de1581731a0510a9cf2d5bc032403cf71fe650426e446cbde0115c8a0dcb9b49` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/external-integrations |
| `finalisation-orchestrator@sha256:ea27c5af626f02c5c155e5d275a8e57e07bb7c7c9bb097c32a89b374fd61ab09` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/finalisation-orchestrator |
| `flashmint:77.7.7@sha256:f805a2437b56286baa0f599fb099ab2138f19c3279c7d20332fe7f5787124811` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/flashmint |
| `forensic-pack:77.7.7@sha256:fda13e62304d2d575782041b3ea80341f623a0ab8886e3cd30811fd9e932f8b9` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/korenet-akskoreneet-forensic-pack |
| `frontend:77.7.7@sha256:aa72b443bafb23de7b042a8993d9c58acdbec64b9b78e95514a224d3d338a2ab` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/frontend |
| `gadget-portal@sha256:62ff2ef8ab922bb86d05aca27ddec710869b04271f7a69cefa043bf44cecabc9` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/gadget-portal |
| `gbcc-dashboard:77.7.7@sha256:89ea3ced26a8264aef90315eb2bd119cd598943ccaa622e4625e775e1a1df326` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/gbcc-dashboard |
| `gbcc-transaction-flow:77.7.7@sha256:d2b8be660d8040e0ebfe7ea1cf02a5dff5497e4dac404881f442f8b520660fbe` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/gbcc-transaction-flow |
| `gbcc-transactionflow:77.7.7@sha256:050a020bd91eba555d2ceb01205817a70f345bf0059bbd0e20b3520b34a1e06c` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-gbcc-transactionflow |
| `genesis@sha256:9b5a2aa4cf0337e8e0c506e6baf8bee94d9ed82efbd76fde89e3586379535142` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-genesis |
| `ghcr.io/actions/gha-runner-scale-set-controller:0.12.1` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | arc-systems/arc-controller-gha-rs-controller |
| `ghcr.io/blockscout/frontend:v1.34.1` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/korenet-akskoreneet-korechain-blockscout-frontend |
| `ghcr.io/dexidp/dex:v2.41.1` | `mutable tag, no digest` | 1 | 0 | Always=1 | other=1 | argocd/argocd-dex-server |
| `golden-age-system@sha256:81b164cda954b81df14e742c6aec35a425e4989b20d163a1170dc3f954ae9b02` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/golden-age-system |
| `governance-dashboard:77.7.7@sha256:ddbd660596c7456ebde25e074a9f05279e568fa663ffb9c3f4f87ca26474f193` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/governance-dashboard |
| `governance-dashboard@sha256:7461b474c51bc3cf11e67cd60d67ed3ac9db91890bdaa1ece2b62c425d818967` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/governance-dashboard-governance-dashboard |
| `grafana/grafana:10.1.0` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kip-monitoring/grafana |
| `gru-module@sha256:7ed9fb21e3b1fc5c7c6a8b1b9aaae886745e987edd1d9404f1066e37c7274b20` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-life/gru-module |
| `gssc@sha256:d9a6348ed95661d69616b616acbf693d6dda35236080705590de8b9d2ccafdeb` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/gssc |
| `healthcare-module@sha256:28c23dc854aeaab429dccd9e68ce5dc005f0d97d66bbdbc239920527ba267a19` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-life/healthcare-module |
| `hummingbird:77.7.7@sha256:38d27a09dce99259c5b6ed11cabde15efee6a8e7794bf1ecb73f1a92c9d9cdb6` | `tag+digest` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/hummingbird |
| `hummingbird@sha256:623ea0622c24a26221b650926202a75717f516c0c15fe8a4d05202465e30b9b4` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/hummingbird |
| `inspectorgadget-web:77.7.7@sha256:5c4c07d520f1f5526847f9799d980bf8e3985a239c0d3c7e85d71c9b11a2c1ca` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/inspectorgadget-web |
| `inspectorgadget@sha256:4a194dc752b9176a42dfbe97975d3b9b85ec5b6121f332d46333438e9416b39d` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/inspectorgadget |
| `integrations@sha256:bca4bc59de9c5f309fac0d77fe59a1226f559191b405b5b7d71724623ce54619` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/integrations |
| `intent@sha256:8f0f782b8479f1795b6c45d838fa64e0e38ca3738e2533292c319d0a5243dbd3` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-intent |
| `international-receptors:77.7.7@sha256:d3e0adee6219491ed7e8d3369136598c0f908b46108b7835bce9144df21040e1` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/international-receptors |
| `international-receptors@sha256:2c59eab8dcae69f96c276762dde9f2cf480ccad8a9f4d5ebe642bc6771c2f1b3` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/international-receptors |
| `investec-pb@sha256:78722c268bdbcddb65ffa7cd105c31b04a14b28524b471aa6f9016cf9ace7d54` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/investec-pb |
| `inward-collector:77.7.7@sha256:ebfe7f6086dc6700d78be86bd4df241102db5978a8c707d4b2272b449c4ce939` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/inward-collector |
| `irr-dashboard:77.7.7@sha256:8ba66acb881df38e8a9d7d1766cb7243f4d88c287d8db53fb262ac1c56f76dcf` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/irr-dashboard |
| `jaegertracing/all-in-one:1.57` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/jaeger |
| `jpm-genesis:77.7.7@sha256:ce6744d1a63c451803a7f13bda11eb4dd147e0b42b89af95447a17b882b93bee` | `tag+digest` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet/korenet-akskoreneet-jpm-genesis |
| `jpm-primeval-source:77.7.7@sha256:4e5df977dfbadee764db3f78559122ca2e7891ae5c6e888145147724330f8ffa` | `tag+digest` | 1 | 3 | IfNotPresent=1 | bank-connector-bridge=1 | default/jpm-primeval-source |
| `jpm:77.7.7@sha256:cf39c7d373938b943660c813b49165846ffc32e0cd54bce1eb0f488878353f13` | `tag+digest` | 1 | 3 | IfNotPresent=1 | bank-connector-bridge=1 | default/jpm |
| `jpm@sha256:f6db6611df70a0eeaeeb6fef44f3a06d419d3d5577505656324fcbad86358a1f` | `digest-only (tagless)` | 1 | 3 | Always=1 | bank-connector-bridge=1 | korenet/jpm |
| `kcm1-launch:77.7.7@sha256:ba13189ed31c818e561d85daf6dc68d64a1e7935908bee15cff361544574f292` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | korenet/korenet-akskoreneet-kcm1-launch |
| `kcm1-trading-frontend@sha256:7f8ceacc3c4c85308a39f710b95ccb429736f336e2316f5212bc1a63cb8cf835` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/kcm1-trading-frontend |
| `kcsa:77.7.7@sha256:4e3a77510c5efe1eee54d34b64ffd6d89f745d17cbb030e3785a378ee18084d5` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/kcsa |
| `kip-dashboard:77.7.7@sha256:e3ffebc83911e352e1a928c1281587131e67ae936e0b0d23c6047b6a9435784a` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/kip-dashboard |
| `kma@sha256:269424bb6765fe5ed04bb1b5f8373a4aeee5f5c94bd34a795e73de78e8aa8deb` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/kma |
| `knowledge-graph@sha256:d9b68d476bf5a4212f1a6d5ebbaf416b507dd2aad95eccfef21384351de3cc37` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet-copilot/mcp-knowledge-graph |
| `kong:3.6` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kubernetes-dashboard/kubernetes-dashboard-kong |
| `kore-bank-artifacts@sha256:35d1234fee595518e0c67e9bb115400d2c67b8c5199d3bf0199cb050dc2e39f4` | `digest-only (tagless)` | 1 | 3 | Always=1 | bank-connector-bridge=1 | kore-system/kore-bank-artifacts |
| `kore-diplomat:77.7.7@sha256:128b41ab812b10e535e19d6b608c8f4c1d72514949ce72557e2460c45fdb497e` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/kore-diplomat |
| `kore-diplomat@sha256:ff539e9aa12c38fc24c6ba92fa129d9f5d4bff757a21e3a5af016109c171e41a` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-diplomat |
| `kore-jpm-callback-unifier:77.7.7@sha256:30d9a5d4d3aa2cda1977e0aea1ded8a97dcb27763e69e60ff16d52cce2ddcce8` | `tag+digest` | 1 | 3 | IfNotPresent=1 | bank-connector-bridge=1 | default/kore-jpm-callback-unifier |
| `kore-jpm-ledger-oracle@sha256:580600549a78e6a9408338580d91e178f6b100533e3e717693371c9315940a15` | `digest-only (tagless)` | 1 | 3 | IfNotPresent=1 | bank-connector-bridge=1 | default/kore-jpm-ledger-oracle |
| `kore-ops/rails-exec@sha256:845a4a5db1859f0a624409f6063cb3d3c4a65901846e9a7c755c0b35cd038086` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | korenet/nostro-rails-exec |
| `kore-praetor:77.7.7` | `mutable tag, no digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-praetor |
| `kore-praetor:77.7.7@sha256:ef223752b1be8bd4b6602a43cb0a14cfb7f16c39a2bd40740d2b9c605bc3767b` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/kore-praetor |
| `kore-regulator-packs@sha256:f44b202f053aeb60f838d3d1763fa2a06fa813a8d8a4cf323d239e981ad6970e` | `digest-only (tagless)` | 1 | 3 | Always=1 | other=1 | kore-system/kore-regulator-packs |
| `kore-verification-portal@sha256:538939283dab21bcf342766bb24bfd3311b840b312a45c7981e64a2d1ca436f2` | `digest-only (tagless)` | 1 | 3 | Always=1 | other=1 | kore-system/kore-verification-portal |
| `kore-veritas:77.7.7@sha256:24680f0ef5502a2d9d247f34d1c5291d3b74bc52f18c5fa6006a1cb0e8bde047` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/kore-veritas |
| `kore-veritas@sha256:d597fb5ab215fb99db7c00c16a4ed9009a58daa7c32e197031d6e9ffd46bdae8` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-veritas |
| `koreacademy:77.7.7@sha256:d23df7470e2daecf1d6685264a5c424e69ac1ee16dfc32fec3731d9f4c4d0501` | `tag+digest` | 1 | 8 | Always=1 | other=1 | default/koreacademy |
| `korebank-ledger:77.7.7@sha256:adc7d23651bec6f5c16ae239bf9df9bb3e3cf17c146cba2ffb1ae0eb5ebcc12a` | `tag+digest` | 1 | 3 | IfNotPresent=1 | bank-connector-bridge=1 | default/korebank-ledger |
| `korebank-portal@sha256:f93645d1690f8e94e2a09d062d25fd019949318f01760e17b2466e1ebd9e0fe3` | `digest-only (tagless)` | 1 | 2 | Always=1 | bank-connector-bridge=1 | default/banking-portal |
| `korebilling:77.7.7@sha256:58772e7c1ec19cd09485144ec79b1658edf2757d496024bd94b1748c577efd73` | `tag+digest` | 1 | 3 | IfNotPresent=1 | other=1 | default/korebilling |
| `korebtc-watcher:77.7.7` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | korebtc/korebtc-node-watcher |
| `korecard-issuing@sha256:7fe2daa2abe23e16ca638897416fc9bd6c234c120cfb038ae0d051b4a378296b` | `digest-only (tagless)` | 1 | 3 | IfNotPresent=1 | other=1 | default/korecard-issuing |
| `korecert:77.7.7@sha256:68e142f569f9e764becbbf5c5b8503c2b1cd6078c5b7cc10be964efecabe6fd7` | `tag+digest` | 1 | 1 | Always=1 | bank-connector-bridge=1 | default/korecert |
| `korechain-api@sha256:5302b89f178538c400164a2f95ab59b4eb18f8dadb3a7dca9ebc0d4dfcda696b` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korechain-api |
| `korechain-broadcaster:77.7.7@sha256:75cb9344a1df28f0bf1dd8ed81dc416441fd40d991a47eb8d5d2a89031583bc7` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/korechain-broadcaster |
| `korechain-deployer:7.7.7-estate4` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | korechain-mainnet/bridge-relayer |
| `korechain-orchestration:77.7.7@sha256:55980e16f0baccc3b2d9c2d34232a8bd6cd8d07c1aadbdcce3ef359bc534d028` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/korenet-korechain-orchestration |
| `korechain-settlement:77.7.7@sha256:0d69a84c022eb0df01d4fc300a338d8f751fc55fd743bbb47db430bdac7aa9d4` | `tag+digest` | 1 | 3 | Always=1 | settlement-critical=1 | default/korechain-settlement |
| `korechain-validators:77.7.7@sha256:34a3bc203488aef84485375fd7aa4ef6aaadc155b388285d2f947c6bcfd19fd0` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korechain-validators |
| `korecollateral:77.7.7@sha256:122713359db8bba56704cb3039514a192e4f22d8fa15e158ecea95cf3a22578c` | `tag+digest` | 1 | 3 | IfNotPresent=1 | other=1 | default/korecollateral |
| `korecollect:77.7.7@sha256:b2aeb3d28fd7bfa592127ae7e8b0bb90de055dfe457f3cb6b709e78349fd19f5` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/korecollect |
| `korecustody:77.7.7@sha256:5b3d589a9a6238a58117c2d2bae0d91f535bc2b38a2919fa14142c7384eb1163` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/korecustody |
| `korefees:77.7.7@sha256:92eedcc9e2febac9addea141725b15b62353585bede307171e9dfe9814fd13ef` | `tag+digest` | 1 | 3 | IfNotPresent=1 | other=1 | default/korefees |
| `korefx-treasury:77.7.7@sha256:a947ca1fa716c57a13146f374ce1156494282868ed8c31ca2b0224512205214c` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/korefx-treasury |
| `koregl:77.7.7@sha256:7dd9ffa5895ed6b64fe0c5fb8de9a9d9a438ed920fcc476f4e048c7e4ed6eb07` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/koregl |
| `koreglobal@sha256:687b5792a8bab36a3e5fd808a34847f0a80096526e9a81ef24af0560ef41c2cc` | `digest-only (tagless)` | 1 | 3 | Always=1 | other=1 | korenet/korenet-akskoreneet-koreglobal |
| `koreguard:77.7.7@sha256:7809f2d2be3c8d3ddeb163a3304aea65975e648fe303498a672e022bd32050d6` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/koreguard |
| `korehq-dashboard@sha256:adf525333b8eaa3b0b8fed8376b03aa7b62e566000b9d2978045f7f4dea25b6f` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-umbrella/korenet-akskoreneet-korehq |
| `korehq:77.7.7@sha256:e840f777a7d946ee3df00e515ed15296ed1e76810e4416afea0d53eeb73c5e9e` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korehq |
| `koreid-bank-settlement-control@sha256:beaa7338c48e3e3b71ff7bf2ecd9817035057849e4fdf2a765d10682b280fc71` | `digest-only (tagless)` | 1 | 2 | Always=1 | settlement-critical=1 | default/koreid-bank-settlement-control |
| `koreid-platform:77.7.7@sha256:4eee3c1c98c56f09d1526dfca9c1affe7d7f60fcd116c7216e7a0b24ba47e714` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/koreid-platform |
| `koreid:77.7.7@sha256:6a3918e3fc936ecee1cb309d3003dc05a42203472114bc9782f76dc30af02571` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | bitcoin-core/koreid |
| `koreinsure:77.7.7@sha256:14eab3399fad2935e2ccbd00bdf80e64c84c9112fca24331cac100bc471e74eb` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/koreinsure |
| `koreiso20022-module:77.7.7@sha256:418bed8b48294a0e57a4be36e19d18a9b4bbb6e7e3e7d72a6ded0289de2cd170` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/koreiso20022 |
| `koreiso20022@sha256:a4c944e45078bdd2bde915a921f77962a3085bfd87c23d6c3149ed326c57bf79` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/koreiso20022 |
| `koreiso:77.7.7@sha256:032bf63aca866ea302a220fcaa6c0f686a80472f5f97546f17588dec9292fff1` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/koreiso |
| `korekyc-register-sync@sha256:88c1f4dc04f0155a5d92f4ffc808e01f75780de871a1ad3d4b8e98376b55c324` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korekyc-register-sync |
| `korekyc@sha256:c328572837d20d7a3a0efeec05d3d1694ef3e5ce86ecac4352b2560aac63e054` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korekyc |
| `korelend-platform:77.7.7@sha256:261d22cb813b3b5bb64209fb41ebb10a96eb392cc77b7e3b71869945bdbe5dac` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/korelend-platform |
| `korelimit:77.7.7@sha256:dd297c16c4d21737efb646be6644a797ea6a64222593ed7702501d936141268e` | `tag+digest` | 1 | 3 | IfNotPresent=1 | other=1 | default/korelimit |
| `koreliquidity-intel:77.7.7@sha256:d5974ff4220292f503e85ad92e4f682172d4f72ddc0075b5580d9a6f7eb41dff` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/koreliquidity-intel |
| `korenation-module:77.7.7@sha256:0c2eeaa03f9d5bdbe59f3b79dc2e495e056486af7e5d01d2c582e2424a548cfb` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-korenation |
| `korenation:77.7.7@sha256:0879329b61f4df788a8473a847552641d42f1b8f5b8641438ca38c055da240f9` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenation |
| `korenet-accounts-orchestrator:77.7.7@sha256:cd54482fc37fe503d6b4b310b0b95ceb585a6bfc4c5e447313f810f12e24672b` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-accounts-orchestrator |
| `korenet-activation:77.7.7@sha256:fa5328aadb6d057aa388ce1653b085bd51487cec6d8131a077876cb0454a3c0d` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-activation |
| `korenet-api:20261122-853bffc4f7` | `mutable tag, no digest` | 1 | 1 | Always=1 | korenet-api-base-dependent=1 | korenet/korenet-akskoreneet-corridor-management |
| `korenet-api:77.7.8-sbusfix-20261221` | `mutable tag, no digest` | 1 | 1 | Always=1 | korenet-api-base-dependent=1 | korenet/itt-dashboard |
| `korenet-azuresql-host@sha256:4b6a30985320109356f6ff9b323d5e4f36daa1e1f696b283a102bc1749d0da03` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-azuresql-host |
| `korenet-blockchain-server@sha256:8983f13c4b0f2215464222d1c4ccb93bb892fe9a97a642698c1bb4997305895a` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-blockchain-server |
| `korenet-fastapi:b97f23809940` | `mutable tag, no digest` | 1 | 1 | Always=1 | other=1 | default/korenet-fastapi |
| `korenet-jpm-genesis:77.7.7@sha256:73cdec45cbdbf58083e58b81a4baae2272c269a62f023d3679dd400ed3fd4f85` | `tag+digest` | 1 | 10 | IfNotPresent=1 | bank-connector-bridge=1 | default/korenet-jpm-genesis |
| `korenet-koredoctor:77.7.7@sha256:e840f777a7d946ee3df00e515ed15296ed1e76810e4416afea0d53eeb73c5e9e` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-koredoctor |
| `korenet-koremesh@sha256:4dcae9388703a639aa1bcd580aa4051b732229add207b7284b42e3d2c0335e1c` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-koremesh |
| `korenet-korevalues@sha256:683a503227abf98179a87405bdb1f37b7e1ccbdd6b2919b76aba8814db4999a2` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-korevalues |
| `korenet-ledger-core@sha256:aae6ea6f796f7ee935578dcb61126d3115c74ca49aa59c3408498bc75b78d0f6` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/korenet-ledger-core |
| `korenet-ledgertruth:77.7.7@sha256:7499d5ad4e010d4f4d3c762e6feffe1ae4d69f28a37c7c38d262eeff56a1c9c5` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/ledger-truth |
| `korenet-lick:77.7.7` | `mutable tag, no digest` | 1 | 1 | Always=1 | central-api-lick=1 | kip-system/lick-controller |
| `korenet-lick@sha256:6ca0fdd25e220f05ab0315a16b20438e5870baa029ecf91c189ccbca9b4f8467` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | central-api-lick=1 | default/korenet-lick |
| `korenet-liquiditycard@sha256:6d9cfc2065960e2ff534addd8d816cd5b5eada9f206a899a44aa878e5ec9c042` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-liquiditycard |
| `korenet-monitoring@sha256:7e1a69264ded8832625c1f3e1b60c6f7fd97851abd397b7a50d0531dd1395282` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-monitoring |
| `korenet-omegaengine-host@sha256:eb23829173a9a7fbf57b0f1320c712fcba9cf9b9a3d137fb55c1b51a72805d00` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/korenet-omegaengine |
| `korenet-ops-dashboard@sha256:ea23959a8b12888f856ad768e762197099fdf5522121bc9efcd00c539ceb6f67` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-ops-ops-api |
| `korenet-ops-workers@sha256:93c4ff7474346706d571c936aabec66f054bfc5fa2e655ad953c424d0c9b3223` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-ops-ops-workers |
| `korenet-ops@sha256:ab925a6952600eedc5d22c9a81b53b382f6dcd7de3f13c4389bd98e01270775f` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-ops |
| `korenet-payments-sa@sha256:a41934fae669dd864cbb7fedb1d4d98855012698ef32a970e84f59fbbf3f3728` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-payments-sa |
| `korenet-portal@sha256:d198e1da53d55fdd06c7232d6ed304015086ea18f50c948873931e43addc8924` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | korenet/korenet-portal |
| `korenet-posting:20261221-dupguard` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-posting |
| `korenet-prime@sha256:57fb97025b73e98e9da09ad3efad2a5ce7f0fe1ecfeb09b847167025c1232892` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/korenet-prime |
| `korenet-smartcontract@sha256:297a5d43ea50a1a1eb79082df9636ec2021ed861c184681f9931b515f19fed5e` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-smartcontract |
| `korenet-ull:77.7.7` | `mutable tag, no digest` | 1 | 3 | Always=1 | other=1 | kip-system/ull-api |
| `korenet-ull:77.7.7@sha256:89c4325990911e845b3258efed788c4eacab781574856da3fa1be8dc16e950b1` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/korenet-ull |
| `korenet-v13-api:77.7.7@sha256:003418685f7385bfe9129ff11c3f4dc701a280acdede5d90b4657fbc77493ed0` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-v13-api |
| `korenet-validation:77.7.7@sha256:e840f777a7d946ee3df00e515ed15296ed1e76810e4416afea0d53eeb73c5e9e` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-validation |
| `korenet-whitepapers@sha256:ba841b6402029d178a2caa042de27e15b7ad6563283e29b42e44407d03d320fc` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | korenet/whitepapers-site |
| `korenet-workers@sha256:d62993f2ca13625e1ea8bc75177370f24fd09f2d7411a0f6edb9109dea8e96e0` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/korenet-workers |
| `korenet/afri-commodity-nexus:77.7.7@sha256:94a7df09fbdf19de8c1543723c5b1973ffa231c2527b8e07bd54b6b45b409ba4` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/afri-commodity-nexus |
| `korenet/afri-token:77.7.7@sha256:bbd00ee0f6fd5d2cccb0c0a1414849ae71cbedf36745cd809198ba64370406c7` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/afri-token |
| `korenet/agent-heartbeat@sha256:cf56baa2a19716cc243a2a88e8cd3f609937ba7f55be2c0e0846c9ebbbbaeb17` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/agent-heartbeat |
| `korenet/alchemy-node-gateway:77.7.7@sha256:064b7b61f5ffe4cb2acd88fe3a647029f17176fc9ff38d4e849fe4a63d1d0cf8` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/alchemy-node |
| `korenet/alchemy-node-gateway@sha256:064b7b61f5ffe4cb2acd88fe3a647029f17176fc9ff38d4e849fe4a63d1d0cf8` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/korenet-akskoreneet-alchemy-node |
| `korenet/approvals-host:076e4294f3fdc77c7a5143141156a0cfcd25267f@sha256:19e7dd459107dec8f7bcc444a5e8f0323c2a6f928950aeb4681925d19628dbff` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-teams-approval-integration |
| `korenet/approvals:77.7.7@sha256:58c485837f41820cb194ce27396ef132fea00fdfcac336e4ee1b703b0b4cce85` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/korenet-approvals |
| `korenet/artifact-writer:77.7.7@sha256:75cb9344a1df28f0bf1dd8ed81dc416441fd40d991a47eb8d5d2a89031583bc7` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/artifact-writer |
| `korenet/azureeventgrid-integration:77.7.7@sha256:052ce603f8afb7abc8d96508b5a9e0d3e20b72c44c5b2a1ddabd1b31eb4eaf87` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/azureeventgrid-integration |
| `korenet/benjii-dashboard@sha256:f09556e750af6018a42dd967500fc8636846a4cbbab2c9a9461208d339c760c6` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/benjii-dashboard |
| `korenet/bridge-eth-btc:77.7.7@sha256:f598413a4a97cf1a60230535660da9fa5ea1decf5d1fcc8a838bba7f8f5ca756` | `tag+digest` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/bridge-eth-btc |
| `korenet/card-pairing-portal:77.7.7@sha256:5975174eb117f6bc8dca5dee612ad313a3bc707409863e2f37d8e208fa6583c5` | `tag+digest` | 1 | 2 | Always=1 | other=1 | korenet/card-pairing-portal |
| `korenet/cardprocessor@sha256:d935859c3a6a2c42647abc3018038d43055307e524ac8b439a5d115fd7c2180c` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/korenet-cardprocessor |
| `korenet/cards-portal:77.7.7@sha256:fb5a4c61b09680e2baa8d006804a657425ea6e37766dab06f9925d30ff2a1f15` | `tag+digest` | 1 | 2 | Always=1 | other=1 | korenet/cards-portal |
| `korenet/cardtokenvault:77.7.7@sha256:cf362d0f583969381ee26d17aca62dec1777ee706f3b549059aa67defa508d65` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/cardtokenvault |
| `korenet/cardtokenvault@sha256:0fffc50028d2a720312ba659a0b234acb5aa62d8c3d5b79fe1503e0f919017fa` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/korenet-cardtokenvault |
| `korenet/controlcenter-frontend:77.7.7` | `mutable tag, no digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-controlcenter-frontend |
| `korenet/controlcenter-frontend@sha256:cd1dc13deede15b119b17d692e4d89da214e8cc5563c3a01bbab514d5253c1c7` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/controlcenter-frontend |
| `korenet/controlcenter:77.7.7@sha256:f46135337f9c94d2c46ea00bdc965f6bb20a8b69c698cd4e6af7679a852c8da2` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-auth |
| `korenet/cryptohost:77.7.7@sha256:d158704d9dc9b0c04a7ca44533df1a6cbbd397f38ae922110d64b1a14013a260` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/crypto |
| `korenet/cryptohost@sha256:e5260f0dd1629fa28a10373243d663b99d18784b3924be7c3e27d9e6c9d37e1b` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-crypto |
| `korenet/cryptohostservice:77.7.7@sha256:a32acfa17f0c0989f2715de265ca7162cee7de8145f04ebcec375829f22825ad` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/cryptohostservice |
| `korenet/customer-portal@sha256:f461a8507b8559c09de2b1d585a92bc9721505b4a14a80761c6a550a309b8a2d` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/korenet-akskoreneet-customer-portal |
| `korenet/dead-man-switch@sha256:df925a4e70fa17d9a9612e0d556894dfd48603d8e542957611106e96a652a9b3` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/korenet-akskoreneet-dead-man-switch |
| `korenet/emperor-satoshi:77.7.7@sha256:51e5e5bab0165cc23cfa31a598c9bd0b57a0670567c2025378b734471c6c844a` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/emperor-satoshi |
| `korenet/enterprise-orchestration:77.7.7@sha256:ea1059dcec90c41cf8a680a884a996378426f36ca8a0030b777804698e72cbb3` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/enterprise-orchestration |
| `korenet/enterprise-orchestration@sha256:ea1059dcec90c41cf8a680a884a996378426f36ca8a0030b777804698e72cbb3` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-enterprise-orchestration |
| `korenet/escrow:77.7.7@sha256:379254d1e020779dd0e373977cec96f14178dd92f54a06793ca41a3f3a342e1e` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/escrow |
| `korenet/exchangeliquidity:77.7.7@sha256:420f8ad53cbfad61d9fa5171c40ee5a168114ab38fb230e353d9416e2d10aad3` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/exchangeliquidity |
| `korenet/extensions:77.7.7@sha256:da015943c69785198bbb5d94bbac7d8c2e11b37546cbc108c7da739c09f5d006` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/extensions |
| `korenet/fabric-data:paylockx-logger-fix3-20261221` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-fabric-data |
| `korenet/gbcc:77.7.7@sha256:b8ff404f31b676c1fc22832066a5ac44331234e7f3e6f58a930e37a55042fc48` | `tag+digest` | 1 | 10 | IfNotPresent=1 | other=1 | default/gbcc |
| `korenet/genesis-reconcile:77.7.7@sha256:2ef3597141947072fe973215ddd8841ba4315e47518a7d0a2ea3adbe27cc0127` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/genesis-reconcile |
| `korenet/genesis@sha256:cb335558ad662782b79829d6769b603f182d1677c2ef00ee9bc418b1b6293416` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-genesis |
| `korenet/globalmesh-dashboard:sql-latest` | `mutable tag, no digest` | 1 | 1 | Always=1 | other=1 | korenet/globalmesh-dashboard |
| `korenet/globalpipelines@sha256:c30f94977efe7cdabc96e171e5a93ff6571c1cda8461e2eb5563fc57b8db7ec0` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | korenet-copilot/globalpipelines |
| `korenet/governance:77.7.7@sha256:096b7d888af692c8ee7afd744b8ccc9ddae640541e2cc4c139bc98c04452c317` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/governance |
| `korenet/gssc:77.7.7@sha256:dbb3dca56d4c49e51b0c1d07f0424e94da7bd6e67abc1b071a226d9d036f6245` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/gssc |
| `korenet/kcm2-portal@sha256:058e9c352ac7a70dae332986686654a4f0e9d8b003de11d5e4c1386046c3c21a` | `digest-only (tagless)` | 1 | 10 | Always=1 | other=1 | korenet/korenet-akskoreneet-cardportal |
| `korenet/kcsa:77.7.7@sha256:3147257ca048273e8fdf3fd73a23239c41ff5d765edf6631f91dd668422ce78d` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/korenet-kcsa |
| `korenet/kma:77.7.7@sha256:22cf931bca465bd4a51ece9bb5a6e2c7c4cae33c292117a1d52eed0b150fce6c` | `tag+digest` | 1 | 4 | IfNotPresent=1 | other=1 | default/kma |
| `korenet/kore-jpm-callback-unifier:77.7.7@sha256:2f0b39effc839e783b31ca31e81c35b799f2e158a0e8e963164d41562e6e9c26` | `tag+digest` | 1 | 3 | Always=1 | bank-connector-bridge=1 | korenet/kore-jpm-callback-unifier |
| `korenet/kore-jpm-gateway-v2:77.7.7@sha256:a2afa9ae85efc74c94d7b551f0e1e8bfc1489be28c42ccdca6c3a62aedd60a11` | `tag+digest` | 1 | 3 | Always=1 | bank-connector-bridge=1 | korenet/kore-jpm-gateway-v2 |
| `korenet/kore-jpm-ledger-oracle@sha256:a3a0ded794774d2b9f0ea002f448b4a3d0abbb8bc042126ea1c87ac36fbaf3ae` | `digest-only (tagless)` | 1 | 3 | Always=1 | bank-connector-bridge=1 | korenet/kore-jpm-ledger-oracle |
| `korenet/kore-jpm-regulator-hologram:77.7.7@sha256:7cebab347a47abeb2343fa9c3e3516b673b5eed266e1406a3c8bdc6a783b20f1` | `tag+digest` | 1 | 3 | Always=1 | bank-connector-bridge=1 | korenet/kore-jpm-regulator-hologram |
| `korenet/kore-jpm-visibility-godmode:77.7.7@sha256:93c8fb41500acc65b30c82337718bb7fb2387690c7be39d93908b25bec56230a` | `tag+digest` | 1 | 3 | Always=1 | bank-connector-bridge=1 | korenet/kore-jpm-visibility-godmode |
| `korenet/kore-ops/nostro-reconcile@sha256:597fcfaa9ced36ba1037da5e2b45ce74b1fb42a7fe1268c692a839b0578348f3` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/nostro-reconcile |
| `korenet/korecardgateway:77.7.7@sha256:00198c81d3f81ec465de0e5ab42e0f7202bf49a6db9e273225b958231eb5a8b0` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korecardgateway |
| `korenet/koreexchange:77.7.7@sha256:80d84f04f255dd08ee3fa05f59ad95b8df693695c0d2c55834d8112b12cd6003` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/koreexchange |
| `korenet/koreglobal:77.7.7@sha256:faaadde36f74170b50411589a409c81946fe1d46ff5c7669865130e526343cb3` | `tag+digest` | 1 | 10 | IfNotPresent=1 | other=1 | default/koreglobal |
| `korenet/koreledger:77.7.7@sha256:a5d6eb37f53d8983592c7dd4d363507535ff2bb979b8d0efc02b4eaba8ae4442` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/koreledger |
| `korenet/koremesh:77.7.7@sha256:3c07c8cb62ddac22ed37ca6d9fbb9e119a13791b1bd176cc9d9ca02331d7c499` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-koremesh |
| `korenet/korenation-module:77.7.7@sha256:2fea1063bebec448ad50c0150345f2071f41b8c6670c803fc22b857d08fb9650` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/korenation |
| `korenet/korenet-infrastructure-fastapi:2b00e85f6c2` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/korenet-infrastructure-fastapi |
| `korenet/korenet-infrastructure-fastapi@sha256:be2a86734ac1af6995a91b938c46ae3c8545cb547909fac2cf106f0f32f52fbb` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/fastapi |
| `korenet/korepay:77.7.7@sha256:e0f06ab5847fb7410e5d7d50a6294bdf4a54b86dbc0935c1a00cd515103b21c7` | `tag+digest` | 1 | 3 | IfNotPresent=1 | other=1 | default/korepay |
| `korenet/korepulse@sha256:50d4bb32fc08ec15e3ff82e122af59b731ff4acd5686dc911be24b045f228c3c` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korepulse |
| `korenet/korerouter:77.7.7@sha256:ae62a16c0af974d1f358dc7bd70fe06b27ca7612c7ce29bf4135cc09a4a86d11` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korerouter |
| `korenet/kores2siban:77.7.7@sha256:679d89b1393b17b115883094028ec4a68aff0ae4195dcdb29c87c6d942022898` | `tag+digest` | 1 | 10 | Always=1 | other=1 | default/kores2siban |
| `korenet/kores2siban@sha256:3c85b77571bf805395d6f9872d7b0755fa05de2ca8944743b019bacc3ea93282` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/korenet-akskoreneet-kores2siban |
| `korenet/korevalues@sha256:9e050ebfe5799898f4b262ed779eb686d451d750b3450e5dca4bd3b045ad816d` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korevalues |
| `korenet/korevault-ledger@sha256:1f97bcb43bec9ee839d6fb04eb71b2494ee2e21efca44d6e7b45886a6373219c` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korevault-ledger |
| `korenet/korevault-master@sha256:c4da445572fc654a8eae3f0577fba3b8f3ce490acbbf8fe7d56cfc915241df09` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/korevault-master |
| `korenet/m1tokendeployment:77.7.7@sha256:975b478eddc7bee0940c7b06cf4a7e9607307a7aea36e09e1892e8dc0c8161d5` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/m1tokendeployment |
| `korenet/mcp-quantum-v13-server@sha256:b0dcfade752c40b3dcdad058d95d8be0802a889f0a66e9e368d3d9a30c935378` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-qv13-mcp-quantum-v13 |
| `korenet/mesh@sha256:a25a968196ae691faf5173638175edd1183ce655489aa87969744117837f7a29` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mesh |
| `korenet/movement-orchestrator@sha256:75cb9344a1df28f0bf1dd8ed81dc416441fd40d991a47eb8d5d2a89031583bc7` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/movement-orchestrator |
| `korenet/one-korenet:77.7.7@sha256:259bc36453bcdb9c02d19f5b16d119d573c832be2106696a5938aa9cfe6eb647` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/one-korenet |
| `korenet/paired-wallet-service:77.7.7@sha256:75cb9344a1df28f0bf1dd8ed81dc416441fd40d991a47eb8d5d2a89031583bc7` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/paired-wallet-service |
| `korenet/post-genesis-verification@sha256:2bc5ed14aba848c2ef963276c6841873e8941e1feda2ceaa09a144dfa6e35374` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/korenet-akskoreneet-post-genesis-verification |
| `korenet/pre-genesis-readiness@sha256:ae4f8e433eb771e1cb230c8b017cb3e53a4feed6222059eccbed85f5f0925412` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-pre-genesis-readiness |
| `korenet/quantum-v13-dashboard@sha256:6d5f2c7887c63a4f731d63099fdc8e915f215caadc0a8fa749d5ca5595fa41e0` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-qv13-dashboard |
| `korenet/quantum-v13-router@sha256:c4747e3008982bbabec236b79135442dc968a8bd5ffa4a50f29c2ff6fc7240ec` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-qv13-quantum-v13-router |
| `korenet/quantumhandshake@sha256:0fb31c563d91b525aa4626e6e9b3a2de68d725f5d1fa697c65373e509813e8af` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-quantumhandshake |
| `korenet/quest@sha256:6399d1e5497daa6a6774b191b8a3d277f3da1db8e911d1b94ee745dc5c50cafd` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/quest |
| `korenet/reconciliation-cron:77.7.7@sha256:497d9639872359efc98d6263df0c4b62d0d672fe4061d14770f6e50773c95ca2` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/reconciliation-cron |
| `korenet/regulatory-gateway:77.7.7@sha256:903073f43bbad3fb3482fa932ac2d27c9d96462244c411fe3216b076957a4386` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/regulatory-gateway |
| `korenet/sentinel-sa:77.7.7@sha256:016e55e20270fcf062be6d1b64fd34afc9f0fcd34232a7b22703568d387bda9c` | `tag+digest` | 1 | 2 | Always=1 | other=1 | korenet/korenet-akskoreneet-sentinel-sa |
| `korenet/sentinel-worker:77.7.7@sha256:0e8ca9d0a595721c2bfade369b0b4ad60fa5d8d5ed743f85f1fbb35d96c90400` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-sentinel-worker |
| `korenet/sentinel-worker@sha256:0e8ca9d0a595721c2bfade369b0b4ad60fa5d8d5ed743f85f1fbb35d96c90400` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/sentinel |
| `korenet/sentinel:77.7.7` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kip-sentinel/sentinel |
| `korenet/sentinel@sha256:bcd92795efbb978154fd32ef442f8a1a81b57e715a94cddb133ac10d4d518a4d` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-sentinel |
| `korenet/settlement-authority@sha256:db5cf484fa07cd1cfd3defb7e6cbb0ca82f15677a94456f7a39907b7ca623bc0` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | settlement-critical=1 | default/settlement-authority |
| `korenet/sovereignbridge@sha256:86f9bb6ae2816b361ae059c7e344fd080a0170ea282ca828ffa1c8c9e72b5877` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/sovereignbridge |
| `korenet/teams-inbound-responder@sha256:949380ab6560d617bb382ec615eda31b5425f0c6a6f24adbd78ceb677b4f11ba` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/teams-inbound-responder |
| `korenet/teams-integration@sha256:b539514f1e47671167d9e400df1e2efc58beea16cda98786700907c90119e878` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/teams-integration |
| `korenet/tier-one-trading@sha256:802b3dada2625fed16e733f1a64b93063bcb258bc5f0f3f75cdbabf72f521c9d` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/tier-one-trading |
| `korenet/tokenization@sha256:1f6b29fec08ecca03fa59563b54160876b524d9847ea991c47cc7cc21a8ed1da` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/korenet-tokenization |
| `korenet/treasury-token-control-plane@sha256:5127a0d5bf3528ee5348c60636a8a70c00444119dc0b027e78e6c7694abf2a20` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/treasury-token-control-plane |
| `korenet/ucc:77.7.7@sha256:f1759b71f9668d6977e4012435646e91a0ed39c07b2113c7526cb416dd492256` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-ucc |
| `korenet/v13api:77.7.7@sha256:e3af45e5c37184a9fbd8d2d46e606d82c0f451f3743ee6882a320448be18c3ef` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/v13api |
| `korenext:77.7.7@sha256:dc4661abb48dcdf62612008f5528fe4321190e842380f4fa66d379e7779cdf44` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenext |
| `korenext@sha256:dc4661abb48dcdf62612008f5528fe4321190e842380f4fa66d379e7779cdf44` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-korenext |
| `koreone-chip@sha256:bd93681c18f7790ee2e3f14dbf760e9fae7cb47cd5297311ef242c690e1d1c72` | `digest-only (tagless)` | 1 | 3 | IfNotPresent=1 | other=1 | default/koreone-chip |
| `koreops-autorem@sha256:80e90a9b27bd0c549d6b24131b924cb942605a1d7538fd55c50f024393e78b37` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/koreops-autorem |
| `koreops-pnr@sha256:2798ae37d37186797c6d0fafe896c7195abcf3c235439d047350b36f2e63ff10` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/koreops-pnr |
| `koreorch:77.7.7@sha256:ea983734dbdc2f18b622b71436416bfb25414113a41ce25fff393f14362855ed` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/koreorch |
| `korepassport:77.7.7@sha256:a38a418211a14e48d44c14d3e82391c9b1294ec3faca7c468fece1636551bb65` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korepassport |
| `korepay:77.7.7@sha256:5b19348dc1d0f0a25039fbf995e450932cb4791b2d80d2a297de3e34d4a24af8` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/korepay-orchestrator |
| `korepaymentmirror:77.7.8-sqlcutover` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korepaymentmirror |
| `korepaymentmirror@sha256:0fb262ec4d21e7448709f4eac2962d4e8319558f572001c7d315a429e0683941` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-korepaymentmirror |
| `korepipeline:77.7.7@sha256:887197603ef9a2a9b44a693d020066a87db700c0bf3b1e4555b2e99ff1212ef2` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/korepipeline |
| `korepricing:77.7.7@sha256:31bac7c1613f6a7670c10134a9c9b7837189dcc42868808378d651c69d511b43` | `tag+digest` | 1 | 3 | IfNotPresent=1 | other=1 | default/korepricing |
| `korerecognition@sha256:f16b4268a4129ba36c5508a4934bfc145008924ba21abd7504549e8bad2bb4ba` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/korerecognition |
| `korerecon-ops:77.7.7@sha256:6e7e19ed0d335ec3750d62dc89f41dc3a7d410dc11238aa0cea2349d613434fe` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/korerecon-ops |
| `korerecon:77.7.7@sha256:23e27486168c6dae23690204c2a50c3cdf82dda4ac92059c6a418c046ec15c81` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/korerecon |
| `korereconcile:77.7.7@sha256:640037d84a3f479535c144685b4b108096c3796c9e7ba4d51980cff0137305cb` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/korereconcile |
| `korereg:77.7.7@sha256:06998795e1134245999f3cfbbbeed26e122391f11435f1a621773864336c12a9` | `tag+digest` | 1 | 3 | Always=1 | other=1 | default/korereg |
| `koresentinel:77.7.7@sha256:12d67fc55594fb8e9bd88f987726d625425f608ab086a62c206b3074a6004785` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/koresentinel |
| `koresettle:77.7.7@sha256:546c9db71e8e2abebd91cabc204a19c899ed79b68947b92761796c69d033e9e0` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/koresettle |
| `koresettlement:77.7.7@sha256:87417e8030b8048932a746a6f2f977a410846c474a4048d229797a1eda69cd95` | `tag+digest` | 1 | 1 | IfNotPresent=1 | settlement-critical=1 | default/koresettlement |
| `koresshdelivery:77.7.7@sha256:41897c7ad6a310afa3ea644ba7267afe2f1decbef844d6e009a2c2989fde8868` | `tag+digest` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/koresshdelivery |
| `koreswiftnet@sha256:265654b6990c4e5d628e1e71da6b1c22a252001fae02d4d66f09c5a0737d79df` | `digest-only (tagless)` | 1 | 5 | IfNotPresent=1 | bank-connector-bridge=1 | default/koreswiftnet |
| `koretax:77.7.7@sha256:e5da04c06662542fb13a05fd5f795703f1f50f8227fc4943a8399812dd5e8e51` | `tag+digest` | 1 | 3 | IfNotPresent=1 | other=1 | default/koretax |
| `koretradex-platform@sha256:ae675efd1d97164cb90ae5d307b90c6f52998d07d2cd27071d8a648300285e09` | `digest-only (tagless)` | 1 | 3 | IfNotPresent=1 | other=1 | default/koretradex-platform |
| `koretreasury-foundation:77.7.7@sha256:467ea14a72faaeebb869c4042472f4d76acde3ba5646206f6706946c99edbb08` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/koretreasury-foundation |
| `koretreasury:77.7.7@sha256:b5f3c9cfb3385f2edb880a0ee01f358125fcee7d4d22668cabad3beecc16e9fe` | `tag+digest` | 1 | 3 | IfNotPresent=1 | other=1 | default/koretreasury |
| `koretunnel:77.7.7@sha256:b5d942d70d370694ea63aad78b70004240702698b5ca5da16a76fa0b1bea4bbb` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/koretunnel |
| `koretunnel@sha256:d4d5e1ccc1867a0ce267e663bd67b8eb7ffcef9b57c41e8b480621f759f4d39d` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korenet-koretunnel |
| `korevault-credit-reconciliation@sha256:7eec55b4a17d40896f9a176eddf44c10ddbf1dfe12044f36599329303e6b8301` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korevault-credit-reconciliation |
| `korevault@sha256:9ff66a47c0c7e313dae5f5b86dad10ce0ce615feb942c5cf3a74318e512f2d60` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korevault |
| `korevirtualcardmanager@sha256:22c9ab860f231ea4b278cbb9858a73e9e1bcf6344f13b624c3a679f4f92f2e4e` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/korevirtualcardmanager |
| `korewf-fabric@sha256:ff7c85e826696dff8e010943b7d59219bc33cdbe47e9e74533bf8f7df2ddae12` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/korewf-fabric |
| `kors-audit-replay@sha256:a542c67bdfe7d200fa4f3c1aec7f97e36a77f2c3eda0d7eb58ed044a4953440a` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/kors-audit-replay |
| `kors-crl@sha256:a542c67bdfe7d200fa4f3c1aec7f97e36a77f2c3eda0d7eb58ed044a4953440a` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/kors-crl |
| `kors-directory@sha256:a542c67bdfe7d200fa4f3c1aec7f97e36a77f2c3eda0d7eb58ed044a4953440a` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/kors-directory |
| `kors-gate@sha256:a542c67bdfe7d200fa4f3c1aec7f97e36a77f2c3eda0d7eb58ed044a4953440a` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/kors-gate |
| `kors-monetary@sha256:a542c67bdfe7d200fa4f3c1aec7f97e36a77f2c3eda0d7eb58ed044a4953440a` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/kors-monetary |
| `kors-policy@sha256:a542c67bdfe7d200fa4f3c1aec7f97e36a77f2c3eda0d7eb58ed044a4953440a` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/kors-policy |
| `kors-proofs:77.7.7@sha256:a542c67bdfe7d200fa4f3c1aec7f97e36a77f2c3eda0d7eb58ed044a4953440a` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/kors-proofs |
| `kors-risk:77.7.7@sha256:a542c67bdfe7d200fa4f3c1aec7f97e36a77f2c3eda0d7eb58ed044a4953440a` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/kors-risk |
| `kors-stabilization:77.7.7@sha256:a542c67bdfe7d200fa4f3c1aec7f97e36a77f2c3eda0d7eb58ed044a4953440a` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/kors-stabilization |
| `ledger-core:77.7.7@sha256:bdac09fcbb0fcda675a4c8251ad3d7bad1d99d48afeca6841dbde29ae903eda0` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/ledger-core |
| `ledger-dashboard@sha256:bba2c49b519a3ce488c74d3965052eafe43ad2018ffbcbdd28c3b5a19777710c` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/ledger-dashboard |
| `lick-dashboard:77.7.7@sha256:e0a7d965b920fe504d841922e0f66ebe3dd575b902171cb68cd5d1eff5ac932d` | `tag+digest` | 1 | 1 | Always=1 | central-api-lick=1 | default/lick-dashboard |
| `lickcli@sha256:e840f777a7d946ee3df00e515ed15296ed1e76810e4416afea0d53eeb73c5e9e` | `digest-only (tagless)` | 1 | 1 | Always=1 | central-api-lick=1 | korenet/lickcli |
| `licksovereign:77.7.7@sha256:2174bb9391bbcae3745bca07442b4b2fe108f23e8b9bc56352f1c1e2a4a6f8a4` | `tag+digest` | 1 | 4 | IfNotPresent=1 | central-api-lick=1 | default/licksovereign |
| `licksovereign@sha256:2174bb9391bbcae3745bca07442b4b2fe108f23e8b9bc56352f1c1e2a4a6f8a4` | `digest-only (tagless)` | 1 | 2 | Always=1 | central-api-lick=1 | korenet/licksovereign |
| `life-os:77.7.7@sha256:28dc0921d10cf2b42d04041d973eb9d1f7214c1e03b9f750c648fd72301dca56` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/life-os |
| `liquiditycard:77.7.7@sha256:1e45b61cb5bf3cffafb294584bc443e13958332039356d6a9509641322d45284` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/liquiditycard |
| `livinci-orchestrator:77.7.7@sha256:cdf39d0474263eb85459a544a4d2928ef71e4608d99e79d41262fd390b7feca0` | `tag+digest` | 1 | 2 | Always=1 | other=1 | default/livinci-orchestrator |
| `mcp-access-intelligence-server@sha256:94119de4e539dac0985e58091c66eaa1f6359e30a45c2f6bcddb4c73572a6e15` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-access-intelligence |
| `mcp-aml-intelligence-server@sha256:29df05144b16cdad743a21a511d879de6063d9b941e77f44869c5dbf9c57a53f` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-aml-intelligence |
| `mcp-api-contract-intelligence-server@sha256:8ad60fa8d9d1aad2473ea7ff3900ba39c1d59c282cfd7c63e5e203e0dc3874bd` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-api-contract-intelligence |
| `mcp-capacity-intelligence-server@sha256:1781afbb9d51101683f95a979ec3818db0fb67842ecf8b3030faa176a98e6d5b` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-capacity-intelligence |
| `mcp-carbon-intelligence-server@sha256:8e1ecd0b5643e3c7b45daa52a6465c829d593f3d66138bdf613da0fecb325aef` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/mcp-carbon-intelligence |
| `mcp-churn-intelligence-server@sha256:9f4347eb8de3da8b1c163eefd9deb8298e46846c57fc2acceff4771063f59414` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-churn-intelligence |
| `mcp-collective-intelligence-server@sha256:32db240e82f2ddfc92080365bd68f9a885bd3444c7d76fbf09f68b34d903ed86` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-collective-intelligence |
| `mcp-compliance-mesh-server@sha256:01d90e795d6c649c80e9a2901687e0b7895327452667958056e6197619cdbdac` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-compliance-mesh |
| `mcp-config-drift-intelligence-server@sha256:5fe78d87f1cff0d3578322cb010784198c01213bebb77a83d65ae6b5163c29d6` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-config-drift-intelligence |
| `mcp-corridor-intelligence-server@sha256:80f3a22156d829187f57b0d1d98cef3b43f82bdbb2769ca88466a9499e126230` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-corridor-intelligence |
| `mcp-counterparty-intelligence-server@sha256:996f16edf29dc410ade18ff7b4c80ef08a6b0a7f3089a29a8ad5b3f510a0ee5b` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-counterparty-intelligence |
| `mcp-cx-intelligence-server@sha256:6ee2b392f533a098da91e5b2657a250a21273c33c5c519bcc5f699f0ae3fe826` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-cx-intelligence |
| `mcp-data-quality-intelligence-server@sha256:f3b6ddfe14b405e2a959c5ac11bd0f7c9745ba5a9c5367f3c95714a0f3397c52` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-data-quality-intelligence |
| `mcp-delivery-intelligence-server@sha256:cfdd62aca53af46e24566fdbfbcc4b342d44252c6aa484ff609f388879773082` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-delivery-intelligence |
| `mcp-dr-intelligence-server:77.7.7@sha256:4a2f2f361bb51ae5f36886e7c4b4db394ce5bfd2ed04994ca0a637be553f2e50` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-dr-intelligence |
| `mcp-enterprise-kg-server@sha256:8ff14e3bd1f63062611a9351582676f157282ad872123f936dfc101a60205ffd` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-enterprise-kg |
| `mcp-finops-intelligence-server@sha256:32a9fc22dc4774c2a7d5e5f205b3bb375561cb0a8bb081e7fe8532add6d22ac8` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-finops-intelligence |
| `mcp-fraud-intelligence-server@sha256:d5a1228116fb3a33655b0f5b63a035ed373b64ab639fd40e6556902d806d0ad9` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-fraud-intelligence |
| `mcp-incident-pattern-intelligence-server@sha256:c14c67d84fc5d87a89f898012e6c59611dc392215a21b2da288962550fe3728c` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-incident-pattern-intelligence |
| `mcp-kyc-intelligence-server@sha256:46a2947d1d89a7942af286881aecbe2c3b4fb2ade79d7ea980da042991fafde4` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/mcp-kyc-intelligence |
| `mcp-life-os-server:77.7.7@sha256:6ad0a2dd4fbf04fbb2ab9f542e2b8588881a7ca3a223202a0a2d5dd4c0e0fc81` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-life-os-server |
| `mcp-lineage-intelligence-server@sha256:16ee4395199c246383c14edca665033c10b4a4097c83746e3c9b6a51ed63a25c` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-lineage-intelligence |
| `mcp-liquidity-intelligence-server@sha256:c6b5c3df888bf0d1d6ff7be526427bcd9fb2e1449844ee6f1732e09b85d1ce46` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-liquidity-intelligence |
| `mcp-network-intelligence-server@sha256:77b08dc53a4d3d89aeb7f7f7a667a3e5f538336e8f6268e21c6240f391686e16` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-network-intelligence |
| `mcp-obs-coverage-intelligence-server@sha256:2cf3f53f24514941e6be2327bf32f22716d9a97ee48525d4905935feb5c7c706` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-obs-coverage-intelligence |
| `mcp-recon-intelligence-server@sha256:a8ebc21c32cb15f1b9b676d41e41b3a1a9ded1e5b79fa8bc010aa21e6f04643e` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-recon-intelligence |
| `mcp-regreporting-intelligence-server@sha256:b943ddbbe8affbc2f85ff8abde620175c65b60f01a4a01749849802e9377761b` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-regreporting-intelligence |
| `mcp-release-intelligence-server@sha256:e96bbbbf4dcbf2718a0a79055d115c847774c86418f9fd4a64a46faa44e0960f` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-release-intelligence |
| `mcp-residency-intelligence-server@sha256:6d9c5f5cdfd3f043b94ed6283e2063019649ac8528b3b57e584eb94cf3fb86c0` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-residency-intelligence |
| `mcp-resilience-intelligence-server@sha256:c55840d8362c5af644f5f95d78ca7825f4a54c0461360e975b023d7103dcebd5` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-resilience-intelligence |
| `mcp-sanctions-intelligence-server@sha256:9556d04709a256c6a3da03efb96171120e936579b0bfea9803a436350993c168` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-sanctions-intelligence |
| `mcp-secrets-intelligence-server@sha256:1adc248f3231466063e83479acc9a42c7ed011c9723e87fbbf95fdb1e69ee546` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/mcp-secrets-intelligence |
| `mcp-self-healing-server@sha256:824a82a5545a24b11aae64dffdfd61f98125111d82d139537b34ea99981d3ff2` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-self-healing |
| `mcp-settlement-intelligence-server:1.0.0-20261221-c801816` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | settlement-critical=1 | default/mcp-settlement-intelligence |
| `mcp-settlement-risk-intelligence-server@sha256:f35dc0722cc2515819eea92b82ab140b1f41c69248edfb2e8142c7a467f178ff` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | settlement-critical=1 | default/mcp-settlement-risk-intelligence |
| `mcp-slo-intelligence-server@sha256:6e888ffd43d76ce9018cad52193c846675ce671ff6a7459de8e45ca060a054d3` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-slo-intelligence |
| `mcp-software-factory-server@sha256:b89fb56b1b204f71615a3bf64af7fb169ccbbd3762c6e19375a31029594859c8` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-software-factory |
| `mcp-supplychain-intelligence-server@sha256:c4bc52c0ed571858233cda78311b899a2dd471b305699822e51f16be682734bf` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-supplychain-intelligence |
| `mcp-surveillance-intelligence-server@sha256:262b820e495eb1b54c93f8f08e2a540d232aa2299edc6a3bac0a6eaa8fc2f7db` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/mcp-surveillance-intelligence |
| `mcp-treasury-efficiency-intelligence-server@sha256:5444826539709c57e0ab5a643c35ff291e5cb7077719e97d5beab5bbca80b017` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-treasury-efficiency-intelligence |
| `mcp-treasury-os-server@sha256:82f34ce5461969fe8e9998063dff3c7ab05cd9481dfaaa65cfa92877088d7755` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/mcp-treasury-os |
| `mcp-vendor-intelligence-server@sha256:060857f1ca5ddf96804c0185de33b108da6ac879d8ff9dcb55d2809919dec98e` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mcp-vendor-intelligence |
| `mcp/atomic-settlement@sha256:d2c5fe8f5bd0adf1420c190cf1fbcadcf2fc2fd5e9eca94808d653b793d7be78` | `digest-only (tagless)` | 1 | 2 | Always=1 | settlement-critical=1 | korenet-copilot/mcp-atomic-settlement |
| `mcp/bank:77.7.7@sha256:bc8b8cc4efbd9300b98463cee7adef82577e2fddad169b6a9ed228b23049830b` | `tag+digest` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet-copilot/mcp-bank |
| `mcp/benjii-prime:mirror-sqlexec-20261222` | `mutable tag, no digest` | 1 | 1 | Always=1 | other=1 | default/benjii-prime |
| `mcp/bob@sha256:1c955fa96afb49b5e2570e7ef58915541b4992ef61c509da8f3f2adae9066ef0` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-bob |
| `mcp/churn-intelligence@sha256:e7bc88152313b15eaad63ca1db276b8c920d29d9f1233ea63e2db359c2f0c249` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-churn-intelligence |
| `mcp/compliance@sha256:becc833817f2afce97914dba6ef2e794ccd1577d9c7a129d62993fb477b1eb04` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-compliance |
| `mcp/control-plane@sha256:4e460c1e0929ebd7d501e633e8f5f82a6d95d8faf2cc0e646224448fe07c4150` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-control-plane |
| `mcp/corebanking@sha256:b8b443f1b593999f385ac4331de5fcbe15e4c0902600213f3edc1ad60877ac52` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet-copilot/mcp-corebanking |
| `mcp/devin@sha256:6d82d2dead71e23bdd61b53725ea3d9b68088d10b2e1ad5ab900d065882d022a` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-devin |
| `mcp/enterprise-operations:77.7.7@sha256:1de12ea811cc09ebed5fd246462ab7afceb3c240bf1dd39ad3b58a40f23174c3` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-enterprise-operations |
| `mcp/entra-edge@sha256:9ed75a8059439efe168fa32b96547bc1251a39e029b37f71042b380155100868` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-entra-edge |
| `mcp/escrow-smart-contracts@sha256:c09e233f26894e59a57f5aa530ae2a3d7208a8d55b2b3f54c18962f04ef078c9` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-escrow-smart-contracts |
| `mcp/eventbus:error-relay-20261220@sha256:4bc21aa72da315cad2d17c8835f38baf286f2b70213a6f21b47fcdc33af18b43` | `tag+digest` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-eventbus |
| `mcp/eventgrid:77.7.7@sha256:04971b677a8d63b41ddcb4d622a4ece20569fa359339af0fbb031ae09993d0fb` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-eventgrid |
| `mcp/executor-deploy-guard@sha256:d008cd55bfa503eb6cb80407ebab2916bbe784e3ae92e9f65223d7bb3bef53c7` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | korenet-copilot/executor-deploy-guard |
| `mcp/fabric-proxy:lick-fix-20261222` | `mutable tag, no digest` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-fabric-proxy |
| `mcp/flashloan@sha256:d843bd3c0013856487cfea3ddd8a89d39cde138163f4fa6699880a22d433d527` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-flashloan |
| `mcp/forex:77.7.7@sha256:d8e8cf4c25c07ee63d1bb42a61385aa8ebfb1affc45bc51d52849ee1d63fa069` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-forex |
| `mcp/foundry-toolkit@sha256:1d4e0e4f3a0f2c1873e60cf21064d57cefe9de099de6928932573ef1a80f8d11` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-foundry-toolkit |
| `mcp/fundstracker:77.7.7@sha256:4fea74890de595b76408d47bc91aebbe1480ce30e26e1f989fec54693fbf6efe` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-fundstracker |
| `mcp/gbcc:77.7.7@sha256:5ce845ebf5c7ec9e925a008417ddbdcaac9f01bc82441defe8e1fe60418cf8ce` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-gbcc |
| `mcp/github@sha256:878106a65d3856a945ddae84b1a3cb18acf5c0e59165dd6efdc64bb980706964` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-github |
| `mcp/golive@sha256:9c4c72d5c79f5e4f0923b59ff8dc1575ec336b100bbd02b3de462dcb5aa59464` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-golive |
| `mcp/governance:77.7.7@sha256:29a34bb2fc742e752d25dbb9cda94429f749cd7d04fd11ecacaa796626aef0df` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-governance |
| `mcp/graph@sha256:16f8a056c8adc0a9473192629e421f567db8740777adb345165bdbc12a0c9afe` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-graph |
| `mcp/jwt-issuance:77.7.7@sha256:822e3ad11e42e72c5dc8f42a96336fae3343e53deb3eb22f3c7df9a976aa5808` | `tag+digest` | 1 | 2 | Always=1 | other=1 | korenet-copilot/jwt-issuance-service |
| `mcp/koreaudit:77.7.7@sha256:978a01253bf58d2e474e7df0ba93db49e83b9eeb4d953da301a4eef47b1e67cc` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-koreaudit |
| `mcp/korebridge@sha256:082d2d5828fc196bc34cbcdcd8cd12269f97a1d23a3ac3bc2426c79706ef7fac` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet-copilot/mcp-korebridge |
| `mcp/korehq:77.7.7@sha256:cc37a7151d57ec59f379965f8cad358dc78f71b2fa931b4678e97c7922283936` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-korehq |
| `mcp/koreid@sha256:38899428fc46fd3d29ccb0c1c467ced1d4c33c3d55134101e8036680c78a15f4` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-koreid |
| `mcp/korenation:77.7.7@sha256:950cc1519b40b26f6d07fe497eaaa53f9562a7f2573b7690e41d38d64889f0a9` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-korenation |
| `mcp/korenet@sha256:56573cb9ea2f3d198c8d98faefd91dbcf19eae96fad98a913ee4b3b3b67417ad` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-korenet |
| `mcp/koreops:77.7.7@sha256:454c6809ab81905b363ac329e9d0342c6c227c45da923065ec05f2bcfac6eff1` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-koreops |
| `mcp/koreoracle@sha256:53640cb1b8f2cbe5b6063086b86e2f21f985a90eadfc88ccf88b8bb77842e206` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-koreoracle |
| `mcp/koreorchestrator:77.7.7@sha256:a2ace52ff3856b688f38bbe8b76f614662b7786f09025b92743da24380af4e4d` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-koreorchestrator |
| `mcp/korepay:77.7.7@sha256:5b7fdf5b974349582d6650e65919a3e5bd92170e680d423f4a069144d2f79d35` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-korepay |
| `mcp/korerouter:77.7.7@sha256:21a1adc9ce9b9eb2fa4f32d335dee99738f34bf4777a0ecb42beec822f40ef08` | `tag+digest` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet-copilot/mcp-korerouter |
| `mcp/koretradex:77.7.7@sha256:e36f4d878e17c07dc1fd4342f415c512a3b1376f1442bcbed026703f747636af` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-koretradex |
| `mcp/korevaults:77.7.7@sha256:eebaeac0839f17b1646832f4b8c6de1b015eaba93ba888c9e6aaebcecc90445d` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-korevaults |
| `mcp/kors:77.7.7@sha256:f77b7550a896c0bf8ca9f3c5c307aecf8ba377653c86f60394f6927bd4f5187a` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-kors |
| `mcp/ledger:77.7.7@sha256:ce77d2acc00df8dd327a5b8dfd9f65b259b65d18620fe8024e4cace72c2a8603` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-ledger |
| `mcp/lickdashboard:77.7.7@sha256:8b813ff078a175dc637308e4a9f91493a01ef192008f3eb040a82c8fdb4ea83e` | `tag+digest` | 1 | 1 | Always=1 | central-api-lick=1 | korenet-copilot/mcp-lickdashboard |
| `mcp/logicapps:77.7.7@sha256:fd676f95ef98e67b6af17a6c88f4b616d46a993147f5c01fc165879e1d1243d5` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-logicapps |
| `mcp/omniview:77.7.7@sha256:1c8beee8efa752f15de57d7f5bb11a005a391d5096a17ff11cd6a9b0333cc6db` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-omniview |
| `mcp/onboarding:77.7.7@sha256:2328af4b42d777c130a5af3b9a8c4e8c4f5aabcc5f5b0c1ed097710243703632` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-onboarding |
| `mcp/onekore@sha256:36a49fa9c918207cefadb81a0ada97638d387388bc29b69235b09c7108b9e29c` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-onekore |
| `mcp/payments@sha256:416df18e29999f330ed8a357628359282dccc9f956db3392c7c92a87291d5ba4` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-payments |
| `mcp/pnr@sha256:d218a5068bd36ef29f8439850e0c037bcd1d2c7381f4db4518431c22ae31920b` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-pnr |
| `mcp/presence@sha256:585b6ac934bc1bd0fc7ab1c9f4edc4d9ed58160b25eefec2ad9927cc5ca59e2a` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-presence |
| `mcp/railsync@sha256:864783f68a91d55c230382b7bd4ff0e86ad911573fc69d0da1f8cdd8e2f66eec` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-railsync |
| `mcp/reconciliation@sha256:7e90fb259a5a376dfe139d3a4ab7152dd2aa56a906e670096a71d370365c6bc0` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-reconciliation |
| `mcp/redis@sha256:7a80bee3e35a0ba58e5b5b762346d77936fe6468bc18f1e2c2a6b6f873859d25` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-redis |
| `mcp/runbook-executor@sha256:76287f22112c50f48d30bb588a7798b80397257a37a831adb3ca47c2d4a01566` | `digest-only (tagless)` | 1 | 6 | Always=1 | other=1 | korenet-copilot/mcp-runbook-executor |
| `mcp/runbook-executor@sha256:d8e61ac83178d45700941a9bc4ff9ed2f7bddf5a8e2c74388a63bcd545a7fccc` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/unified-orchestrator |
| `mcp/sentinel-monitor@sha256:3cb43d0f594a15ba5a6019deb6ee8ca226e40e927e5cb37b0d2a1fea56373bb1` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-sentinel-monitor |
| `mcp/sentinel@sha256:93fb1b3a8321b0316c72bb4333a6fa614ff8c7b8c5b50bdce535cd80ab922b5f` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-sentinel |
| `mcp/servicebus@sha256:32259645d14dcf43ec74aebe3c9527160503b727a2ee4cfd8bfa81f3a23edcce` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-servicebus |
| `mcp/settlement@sha256:fd788f2a037fd268f108ce2bab3fd64df00b37772cd31d8f0f8b3e907985e266` | `digest-only (tagless)` | 1 | 1 | Always=1 | settlement-critical=1 | korenet-copilot/mcp-settlement |
| `mcp/skills@sha256:8ca24f12891e5e3bfbea372f1bf727a2d913e5973ee48beb496c42eac098ecaa` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-skills |
| `mcp/sovereign-gateway:gw-fabric-live-20260722` | `mutable tag, no digest` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-sovereign-gateway |
| `mcp/sovereign-signing@sha256:b7d49d7312da5bee9a01ccadedbcc26fad0a77557a22c9425dd2b1c197e29118` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-sovereign-signing |
| `mcp/stablecoin@sha256:42970ac0bbee1d44d1c4aeaef573768fd7bb8ca389dc5ac711d6a8cc316b5e44` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-stablecoin |
| `mcp/suite-products@sha256:167dea95c1293939f4abe27f8a1b33904a1ee221f205777127d685b0ea8d99ff` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-suite-products |
| `mcp/testing@sha256:1bd44b4914e5e6a90ac4f858e2ada88d9dc8b98e445cfef7dfda2e6fc3f0850e` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-testing |
| `mcp/treasury-ops:1.0.0-20261219-6af2a36` | `mutable tag, no digest` | 1 | 2 | Always=1 | other=1 | korenet-copilot/mcp-treasury-ops |
| `mcp/ull@sha256:2c3bb8c3095e4936021afe30849a7a0a421061663c1b2ceebacc47539b162bf6` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-ull |
| `mcp/verification@sha256:f7e45dc5bbab2d1be0f795e300234b46cce4f20bf83c26b739d915356a2e0aa2` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet-copilot/mcp-verification |
| `mcp/workiq-copilot@sha256:6ab4b48428d72dae90cde7f98f4e82079d8e1adf2014ebcfbfaa960be4e000eb` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-workiq-copilot |
| `mcp/workiq-onedrive@sha256:c8c6b825f36777968bf95128308cde7d441027ccc2cc153bfac3e5d45b01abc9` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-workiq-onedrive |
| `mcp/workiq-sharepoint@sha256:6c3eed1a997321d9261bb77ae03ed30a58342d4f4bb0c483e0d3cffafc2c4050` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-workiq-sharepoint |
| `mcp/workiq-teams@sha256:719395611bcdd92d35d479c8669d84f71f489060e70c3eae6450dd7e7c4b68e8` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-workiq-teams |
| `mcr.microsoft.com/aks/msi/addon-token-adapter:master.261215.4` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kube-system/ama-logs-rs |
| `mcr.microsoft.com/azuremonitor/containerinsights/ciprod/prometheus-collector/images:7.8.0-main-12-15-2026-7e45fbfc` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | other=1 | kube-system/ama-metrics |
| `mcr.microsoft.com/azuremonitor/containerinsights/ciprod/prometheus-collector/images:7.8.0-main-12-15-2026-7e45fbfc-targetallocator` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kube-system/ama-metrics-operator-targets |
| `mcr.microsoft.com/oss/kubernetes/pause:3.9` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/tls-secret-mount |
| `mcr.microsoft.com/oss/v2/azure/workload-identity/webhook:v1.5.1-32` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | other=1 | kube-system/azure-wi-webhook-controller-manager |
| `mcr.microsoft.com/oss/v2/ingress-nginx/controller:v1.13.11-9` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | other=1 | app-routing-system/nginx |
| `mcr.microsoft.com/oss/v2/kedacore/keda-admission-webhooks:2.16.1-33` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | other=1 | kube-system/keda-admission-webhooks |
| `mcr.microsoft.com/oss/v2/kedacore/keda-metrics-apiserver:2.16.1-37` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | other=1 | kube-system/keda-operator-metrics-apiserver |
| `mcr.microsoft.com/oss/v2/kedacore/keda:2.16.1-39` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | other=1 | kube-system/keda-operator |
| `mcr.microsoft.com/oss/v2/kubernetes/apiserver-network-proxy/agent:v0.37.0-9` | `mutable tag, no digest` | 1 | 4 | IfNotPresent=1 | other=1 | kube-system/konnectivity-agent |
| `mcr.microsoft.com/oss/v2/kubernetes/autoscaler/addon-resizer:v1.8.23-40` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | other=1 | kube-system/metrics-server |
| `mcr.microsoft.com/oss/v2/kubernetes/coredns:v1.11.3-45` | `mutable tag, no digest` | 1 | 8 | IfNotPresent=1 | other=1 | kube-system/coredns |
| `mcr.microsoft.com/oss/v2/kubernetes/kube-state-metrics:v2.20.0-14` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kube-system/ama-metrics-ksm |
| `memory-mesh:1.0.0-20261223-229431c` | `mutable tag, no digest` | 1 | 2 | Always=1 | other=1 | default/memory-mesh |
| `memory@sha256:ee7da7ca882b1f5806cea57de9bc0310d94c0ca6cd7280dd665d0d99832f6805` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-memory |
| `microsoftfabric-integration@sha256:a0223823bf2ba933f1a05543b7b3a0951d34db0de6e2437b9e469e408ef8a77e` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/microsoftfabric-integration |
| `migration-runner-infra@sha256:363d5fbaa60560127d507a514773832b5ab3f78cd7d13f9fb21d0b9e99111435` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/migration-runner-infra |
| `mlg-anomaly-hunt@sha256:437d370305d47c9c9fd9c1fab07e10475537215c350828932e663f09c1ccdb43` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-mlg-anomaly-hunt |
| `morrisonbank@sha256:01941b88d1e1eb246224b83fffb390e9a7ee5b122fa8910aa96ca0d66a64ce34` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | default/morrisonbank |
| `msteams-notification@sha256:3c66e7a9bffb736d04dc97831afa1d934c8e490274587319fa19456c1d6f7f69` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/msteams-notification |
| `mt910-force-api@sha256:4faf1f8da1b962e92040a22b6dc9beb759af11812f6ca9b8f5d00d24a7f5fcdc` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/mt910-force-api |
| `nostro-fx-monitor@sha256:b40e7fd29b8b0c40ce7a08413d58ab4558fbe861b1db958e094e5bb41a5d4d31` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/nostro-fx-monitor |
| `nostro-stuck-retry@sha256:8ca923ea925ce43c458e25f48426114c7af382f8f21d70e3d4e6f7a572c97a1a` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/nostro-stuck-retry |
| `nvidiaaifoundry-integration@sha256:d60d38d7b45ac96a5ae239c5426d7bf303c894adb14a8c8117733af6345a6757` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/nvidiaaifoundry-integration |
| `oauth2-proxy@sha256:3da33b9670c67bd782277f99acadf7026f75b9507bfba2088eb2d497266ef7fc` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega-portal-oauth2 |
| `observer-node@sha256:2efdaa96819406ad4976f1cbace8b6232977a4abb572fccdedf0591de9da989c` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/observer-node |
| `omega-engine@sha256:bf263cacc2aedf8ce4205bea23cadb595b885a46528d14e27bc7d55521001ea8` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/omega-engine |
| `omega10-autonomous-software-factory@sha256:c5491208c797675ba79375524cfd6e3e334279296d477bd33978802f306a03e8` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega10-autonomous-software-factory |
| `omega10-collective-intelligence@sha256:8914dbd1d7af37410e4e99a9e6de3698757bcaf05ea4814470c41c536b261897` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega10-collective-intelligence |
| `omega10-compliance-mesh@sha256:1401d08042f3b510ea24273d7915069e99ac475b0c220ceb23a9cd5c2b052500` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega10-compliance-mesh |
| `omega10-enterprise-knowledge-graph@sha256:01c7c72bcdb6fd576f84ed2fd610bffd27cb46e5f2694aa15dba939a7391349d` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | bank-connector-bridge=1 | default/omega10-enterprise-knowledge-graph |
| `omega10-self-healing@sha256:0f2646399f70150b82c8cd20282aed8aead5ad41686a03ad48c9e5cfb4338b5f` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega10-self-healing |
| `omega10-settlement-intelligence:1.0.0-20261221-c801816` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | settlement-critical=1 | default/omega10-settlement-intelligence |
| `omega10-treasury-os@sha256:d621129585fd0479e2c75d8a780362c5073289249ecb967603a444122a370857` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | bank-connector-bridge=1 | default/omega10-treasury-os |
| `omega20-access-intelligence@sha256:b1c65666622b92ac42a6f5169f775e18ea58b396956c4a49dc46352b533ef5a9` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-access-intelligence |
| `omega20-api-contract-intelligence@sha256:b703f49fd0fa3656193da3e83855376c6a0d612709d274270c7a303158fb7447` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-api-contract-intelligence |
| `omega20-capacity-intelligence@sha256:62a3b236623efed619f06fdbcd3d9928bf77e64524104da515b4b464622710f9` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-capacity-intelligence |
| `omega20-carbon-intelligence@sha256:3e94e56ef0d4d7499b797a21841f32db80a7c2f46ec2382651401bd171d2026d` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-carbon-intelligence |
| `omega20-config-drift-intelligence@sha256:011d5f61a9e4594674deefe049bb0e9f2c3e9b2d781bb44bb41c35c375d66667` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-config-drift-intelligence |
| `omega20-data-quality-intelligence@sha256:a3540593169d8578ccb28c17be27cce3178421b838291c4cdd0edc985bb78b07` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-data-quality-intelligence |
| `omega20-dr-intelligence@sha256:3bf8e360e5915bc71bab326519f4a25281d86528dd292b7f9959475332a978a5` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-dr-intelligence |
| `omega20-finops-intelligence@sha256:6a462fdac9724a4a5555bd17eaf8e8e1984a62a755e9f071287ced98f0ce07d7` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-finops-intelligence |
| `omega20-incident-pattern-intelligence@sha256:7099f90ffac588956bc78b410d6916c35df425f5a5703701e25877573fb06664` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-incident-pattern-intelligence |
| `omega20-lineage-intelligence@sha256:87da2a91c3b70660a8e825a150d75f204c3a9f6d2c4be733cfff860a807d721e` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-lineage-intelligence |
| `omega20-network-intelligence@sha256:876614ad1285429327ece62c25234d80c830fe75407faf50906131a11e0f161e` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-network-intelligence |
| `omega20-obs-coverage-intelligence@sha256:add3989b000a135f01194fb454a71b48240f02190755101b7420fd47140a7514` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-obs-coverage-intelligence |
| `omega20-release-intelligence@sha256:2ac2748520c19ada3b2fa8562b904558c5182fb535aea9b5c60c3e293d0824db` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-release-intelligence |
| `omega20-residency-intelligence@sha256:0e60344345b6e94dc63adf73dfe6192d4ca97988d25d65b86038eaee978a1c37` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-residency-intelligence |
| `omega20-resilience-intelligence@sha256:1616546f8e8606f54a74648564e94aa2b791436a2582039479c362e56d532910` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-resilience-intelligence |
| `omega20-secrets-intelligence@sha256:1b99b39a2048946a8a7b7689c0c5422d79a5ea30900cc0a122ed99be98b6c006` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/omega20-secrets-intelligence |
| `omega20-slo-intelligence@sha256:53ef21f20bb6086973ff42df9b1285c58ffcc08b737fc8657a32e96f30ac4c90` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-slo-intelligence |
| `omega20-supplychain-intelligence@sha256:d430a04c88c6211426fee9fb5569ba7f41ec22bea7f53f6c5f24e4322599d71e` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-supplychain-intelligence |
| `omega20-treasury-efficiency-intelligence@sha256:1550e0422ecd09cd364a7fc59f95175193d2fd9276093213971415f8d06e29ac` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-treasury-efficiency-intelligence |
| `omega20-vendor-intelligence@sha256:6dae2403f7b5679492ca273235699b6b1390f5c32e49f7ea39d916ab17695fe5` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega20-vendor-intelligence |
| `omega30-aml-intelligence@sha256:dd62f2fc6c268d007370f8b384968d2691150067644420593af94f30a88a03c3` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega30-aml-intelligence |
| `omega30-counterparty-intelligence@sha256:ab3ea2a286d8112089ea17c85ee7d56f08edb5ca8ac60898485ea7146ac4e7a8` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega30-counterparty-intelligence |
| `omega30-fraud-intelligence@sha256:5683a7d4e4ab7da9a52effa3965bd819b164e0e8998bae307e8250c72a4da0e3` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega30-fraud-intelligence |
| `omega30-kyc-intelligence@sha256:d90147810ab675f8a0a536162c7668fd49d5daff7ef29a9d8183709ca61b9333` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega30-kyc-intelligence |
| `omega30-liquidity-intelligence@sha256:e84200ba4f682a71806ec561eb661970739849821d202ff8e6a3cd399910ce85` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega30-liquidity-intelligence |
| `omega30-recon-intelligence@sha256:323915a6b9290298691e96e6fb252897193e0815d36e89ae7eb7deafe9acb50c` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega30-recon-intelligence |
| `omega30-regreporting-intelligence@sha256:f6a03c4e494ca0e2944fac1e7a56b2819ae4bc3f3ad5070ea83a8b21cb9e0930` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega30-regreporting-intelligence |
| `omega30-sanctions-intelligence@sha256:35b25c31704ddb97faef1223158d96c85410060d678132d0afb14ac10281d6fa` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega30-sanctions-intelligence |
| `omega30-settlement-risk-intelligence@sha256:a18bf93e6aeb0aacb13a3ee2f10508f347c0412b9dd1034716961da818a8c033` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | settlement-critical=1 | default/omega30-settlement-risk-intelligence |
| `omega30-surveillance-intelligence@sha256:6f8b8aaff1dcac55e95812a4b349d3eb87716cf3454c20ef7e6d2c1e8b01d928` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega30-surveillance-intelligence |
| `omega40-churn-intelligence@sha256:0e1ecfb498f50d96c8647b03bf97b65b7cb0b6a0a6cbdee96391de46d65a4b16` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega40-churn-intelligence |
| `omega40-corridor-intelligence@sha256:a59dc86431036428623c2e9ecddfd4b885a4446ad164bda7a19c6ecca9a74c07` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega40-corridor-intelligence |
| `omega40-cx-intelligence@sha256:84a2308aaf53e0f243675d2ed629feaa2ddc6f2114fc33b408e0b5acb9c15c0e` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega40-cx-intelligence |
| `omega40-delivery-intelligence@sha256:e456bb21cbe2d13bff42cd67f5c5c1250ecd9b19bd2274e0c31f31275c015be8` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/omega40-delivery-intelligence |
| `omegaomega-korenet-portal:72d6e01df867c393dd0a3ab60b396d65d119b313` | `mutable tag, no digest` | 1 | 1 | Always=1 | other=1 | korenet/omegaomega-korenet-portal |
| `omniview-krpt-listener@sha256:d6a2ad665f307e567661c510fa5ab6f1e82b5e6ff45c54269fe901e5464d751c` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/omniview-krpt-listener |
| `omniview@sha256:a38486ae54b3628cb6db4236dfbcbd312b7a0816014b2d67ddbbda492d35c237` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/omniview |
| `onboarding-portal@sha256:68e8cdbed9a97682124376b56345efa37b2562eb5c4921874e7f1c607e26d253` | `digest-only (tagless)` | 1 | 10 | Always=1 | other=1 | default/onboarding-portal |
| `one-dashboard@sha256:0a1d0616613d09dda3d28567c2cc9f13e44d69cc996a6166e51b1457358ab22a` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/one-dashboard |
| `onofframp:77.7.7@sha256:6f86fbe8b1d782d3c34d1e0b1c7ec002e625a687093c15b7af10c83ac6d06e4a` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/onofframp |
| `optimization-engine@sha256:aad49011c671dec887cc5d559f869df4ee4087fc4c9402a611adb1a5c5e5739b` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-optimization-engine |
| `orchestration-service:77.7.7@sha256:16f5b055c6d00d8887c8b56a0a16a0de817da30cfdaa1fa777928d6942f896dd` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/orchestration-service |
| `overdraft-dashboard:77.7.7@sha256:b71afb688e1f80cbb4a532f99f643b58476bea6c9322ad178b5d80c80c595278` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/overdraft-dashboard |
| `payblockx:77.7.7@sha256:e7873d2a52392fb255f01c9daf15876cd30faf7cabde8213254e7368af293a17` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/payblockx |
| `payment-confirmation-fabric:repair-20261218@sha256:e919ce5f4997d591a86b808989b6bee25e9f54983269db1ae5bcf4b4d55d71b4` | `tag+digest` | 1 | 2 | IfNotPresent=1 | bank-connector-bridge=1 | default/payment-confirmation-ledger-bridge |
| `payment-confirmation-reconciler@sha256:bad889422d8be7679060dc166db623fe76f80346202e1d3becf7e76b46696566` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/payment-confirmation-reconciler |
| `payment-diagnostics:77.7.7@sha256:1cd732ff67e1f591f46f9640f14fd313f4de5744b3029c6391fdfe44f94a1605` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/payment-diagnostics |
| `paymentdiagnostics:77.7.7@sha256:0bcfad8a6a389c671921df357a8fbfe19ddff0d016d8d4659fe72b72d09fa8f2` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/paymentdiagnostics |
| `paymentdiagnostics@sha256:0bcfad8a6a389c671921df357a8fbfe19ddff0d016d8d4659fe72b72d09fa8f2` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-paymentdiagnostics |
| `paymentreconciliation:77.7.7@sha256:5445d54450af370659bf2f61d31a3eb4cb1516c854931f0a37345cc09bfd1d5e` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/paymentreconciliation |
| `platform/korenet-platform:77.7.7@sha256:8647abfb285bd2134b35e22c0887c73e741cf67f294800ecaa269f550d79c251` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | korenet-copilot/korenet-platform |
| `postman@sha256:4316a438c6ad2b99a5aa508ab0106892b6344427cb2d30f6d13d6abb25c705a6` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/postman |
| `prom/prometheus:v2.47.0` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | kip-monitoring/prometheus |
| `prometheus:77.7.7@sha256:53a3a49d27affbef68e991266533f13cd15f299e32c374f7c26613027f64a9ba` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/prometheus |
| `python:3.12-slim` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/ms-vale-proxy |
| `qsm-relay@sha256:ccdde73f693610082b24a69c9c614d3c10f9c447467296bdecf51e41e774ba8d` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | korenet/qsm-relay |
| `quantum-handshake@sha256:fc10bd96bf74121661e7f240455ec8ce026273da63d86f8d8fd71f616cc13357` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/quantum-handshake |
| `quantum-sovereign-launcher:77.7.7@sha256:3b0531bd0e78d2c45bdb8ade8f8cd6319937a1d9869ceaa8384ded6190916482` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/quantum-sovereign-launcher |
| `quay.io/jetstack/cert-manager-cainjector:v1.13.3` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | cert-manager/cert-manager-cainjector |
| `quay.io/jetstack/cert-manager-controller:v1.13.3` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | cert-manager/cert-manager |
| `quay.io/jetstack/cert-manager-webhook:v1.13.3` | `mutable tag, no digest` | 1 | 1 | IfNotPresent=1 | other=1 | cert-manager/cert-manager-webhook |
| `quest-dashboard@sha256:791f50028f5a9459a47124d39facb5b3f38fab5bfe215d9988ec75cbfb913f8f` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-quest-dashboard |
| `rails@sha256:46032c15f0dc8977c8ddcbb9bf0eed45fe90ab80f36e817c776fc5c38b638fb3` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | bank-connector-bridge=1 | default/rails-provisioning |
| `redis:7.0.15-alpine` | `mutable tag, no digest` | 1 | 1 | Always=1 | other=1 | argocd/argocd-redis |
| `registry.k8s.io/ingress-nginx/controller:v1.13.2` | `mutable tag, no digest` | 1 | 2 | IfNotPresent=1 | other=1 | ingress-nginx/ingress-nginx-controller |
| `reliability-service@sha256:e840f777a7d946ee3df00e515ed15296ed1e76810e4416afea0d53eeb73c5e9e` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-reliability-service |
| `rtgs-connector:7.7.12@sha256:4eb7194de518d3611489d6650f5c3d4014d13dbf72c949ead92b56558b78707c` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/rtgs-connector |
| `sars-efiling@sha256:e5013fd7fff5621985c842ca1d7fd944584baa447b5a37f76f78e4e7c1f3663a` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | korenet/sars-efiling |
| `satellite-network:77.7.7@sha256:82c6eb14704b9cd616fec1852ff32832133b985ff2bad94c87830fb0e636c65d` | `tag+digest` | 1 | 15 | Always=1 | other=1 | satellite-network/satellite-network |
| `satellite-verification:7.7.8-sqlcutover` | `mutable tag, no digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-satellite-verification |
| `search-events:77.7.7@sha256:d0341579c7b6e2e5be890a6bb13155955961f4a311e20a58980ed41380b17b4a` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/search-events |
| `sentinel-dashboard@sha256:08b8d80456a3589d29a4a261b13449b12b2b3b1b3c99365cb0514aa620e9f81a` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/sentinel-dashboard |
| `sentinel-enforce:77.7.7@sha256:028ae76f34611c22cf739c4b323767539c0fcfc1d8d91d72fcf40dbc6059abde` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/korenet-akskoreneet-sentinel-enforce |
| `sentinel-enforce@sha256:3a8f7622bd3d1e98cee53991a880416d71dc3bba6d097cd7ba114e66165db615` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/korenet-sentinel-enforce |
| `sentinel-krpt-api@sha256:e8648a9d8d9fb8b28ac89dc5f98e05a454d0aca54e0d6adc1045683065e0e4d0` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet/sentinel-krpt-api |
| `sentinel-module:77.7.7@sha256:bee3c1d66be424932f3f5a994fad2a2f66c9bac18dfdfbab7ab23fc909054172` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/sentinel-module |
| `sentinel-persona:77.7.7@sha256:ea4fa01d12404bdca6ebcb99151924c1b7a9aaceebbfb8c5a1279580b6532726` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | korenet/sentinel-persona-sentinel-persona |
| `sentinel-web-api@sha256:e0dc964cfb3d814cfd157eda49c89ac4838fb3c8a2003c21b1273f877b61821b` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/sentinel-web-api |
| `sentinel-web-app@sha256:a486f9dfcc0cc39478e213e0f7ab8f51268d9c4c430898a92ad3708f9083d438` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/sentinel-web-app |
| `sentinelcli@sha256:6767517962db7262f0b1f32842ee449ac7370f269182df9025b87a694aa97188` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/sentinelcli |
| `settlement-authority@sha256:c9480587d95b6355136b3ab6df12138a5eb004b2522ab61b59052e6e68e60edb` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | settlement-critical=1 | default/korenet-settlement-authority |
| `settlement-clearing@sha256:fad203514e05bdfd1e95231d760cc32d7e7850572d137d8464dbcb08eb7d99b2` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | settlement-critical=1 | default/korenet-settlement-clearing |
| `settlement-observability@sha256:2371284acce36c693c42df29fb6b7b100d83861f2375b718e4770fb3531139f0` | `digest-only (tagless)` | 1 | 1 | Always=1 | settlement-critical=1 | default/settlement-observability |
| `settlement@sha256:d83d18ea1d7321774f2289284c56701f2cc845b15529465f6a3654e04959416c` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | settlement-critical=1 | default/settlement |
| `settlements-dashboard@sha256:776205b1092be4f5c7834e60a3bc0e6648fe06860e936578e23a2c13cbac959a` | `digest-only (tagless)` | 1 | 1 | Always=1 | settlement-critical=1 | default/settlements-dashboard |
| `signalr-integration@sha256:b5cc03b8424da8507753c6776bddbe8d68b4dfee3ffa928ac9953b5a5e4572c5` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/signalr-integration |
| `signing-portal@sha256:56fc3735ade1e143b590853b29399c4453da51d130eefa0c43fe5b2b3ca6d1a1` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/signing-portal |
| `simulation@sha256:62a545640b112ff0a592eaaa84601fad052b0b9aa97d2049324bba3dfdd9baae` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet-copilot/mcp-simulation |
| `smart-contracts@sha256:429335237631e06758df1da0093a3a7c499f4c27666b4fa4561358ae2a7eeefe` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | default/smart-contracts |
| `smartcontracts:77.7.7@sha256:b9b429a9d842e4545521787dc537f63f7ea2181b3f3990554bceb60dd2d00a59` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-smartcontracts |
| `smartcontracts@sha256:b9b429a9d842e4545521787dc537f63f7ea2181b3f3990554bceb60dd2d00a59` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/smartcontracts |
| `sniffsniff@sha256:04261c370e2b0c70d8f86e0a79fd5e3b24e83ec364a9ac17d321b9f4b2befa27` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/sniffsniff |
| `sovereign-chat@sha256:627f84e0ed5f149f596a90b671c9dc99e5f67910b7512c9cc75a43238ec3d880` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | korenet-copilot/sovereign-chat |
| `sovereign-core:77.7.7@sha256:7cacc07f685b1a56f7afe174baf01e6abd7e2f3cff4ada51e08846093a2588ef` | `tag+digest` | 1 | 2 | Always=1 | other=1 | korenet/korenet-akskoreneet-sovereign-core |
| `sovereign-core@sha256:cf8a8b0cf28c0c1a166fb2ba26f417768b0f9b623191648dc3295a239f97bdef` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/korenet-sovereign-core |
| `sovereignglobal-module@sha256:1e1ed5bd2ceda0bb16789c0703f20914e6bbc847e8d1e3e534865c8444f3a140` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-life/sovereignglobal-module |
| `stp-engine@sha256:2c4e27de19956f9fb944c78e21893b7d5878eac60e7615bb997e389054cc8277` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/stp-engine |
| `stp-module:8.7.0@sha256:94840a26f8791152bf9f8b3d007feffc735f181799ea68f241f721a49f457e7a` | `tag+digest` | 1 | 2 | Always=1 | other=1 | korenet/stp-module |
| `stripe-webhook-injector@sha256:1e703cdcb7a498621defe9258ed03dc7a73f9c76cf6ce5deee9c1b2249246ad6` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/stripe-webhook-injector |
| `stripehook@sha256:298a183d044e78e8238d10e14ead5249224e05e2d01b6197ff81a13fcc78d182` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/stripehook |
| `swift-dashboard@sha256:aa2ec478b64d51ee3c49ab92766f377a003e2842420fcedb47a49cb5a68eda74` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | default/swift-dashboard |
| `swift-gateway@sha256:265654b6990c4e5d628e1e71da6b1c22a252001fae02d4d66f09c5a0737d79df` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/swift-gateway |
| `swift-gpi-oracle@sha256:7ee6b3bd1f7e06618f39ce9a72ffbeeb2c47a90b5b67b8149a6621bad0c205b3` | `digest-only (tagless)` | 1 | 1 | Always=1 | bank-connector-bridge=1 | korenet/korenet-swift-gpi |
| `togglemanagement:77.7.7@sha256:701c47cee0b10e1c16e2026e0d39bb9b1f6c1720032405e5f60a305e1ca94d49` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-togglemanagement |
| `tokenization@sha256:82d2fca47c8ae800cfa8820448b4b524aae47a890f314031054a42f60141aca7` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/tokenization |
| `treasury-dashboard@sha256:61528f976ea5b1ac212f248ad38b1612d7a13bd899b48d7c84cc9a2451bdd6ce` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | default/treasury-dashboard |
| `treasury@sha256:a52c88d4785d27dc4e8f8fb56e835ae5998e7330e9568f5793c4ee8fabb26cf3` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/treasury |
| `treaty-module@sha256:49f34603f60395c0114da3a6c98a76e4d0c1f7849338c81f63fc379c5d6ee657` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-life/treaty-module |
| `ual@sha256:a9dd149e8b0e4184da6ee5af798c3bb01a02df2abb6c0499a101bfd8f39c62d3` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/ual |
| `ubi-module@sha256:16c47b366a78d96e110b584ea8c7e691085301a7d2fdba19b0bf858ae53c476b` | `digest-only (tagless)` | 1 | 2 | Always=1 | other=1 | korenet-life/ubi-module |
| `ucc@sha256:c352b610ee01a41e75836b93010127642bbb845900c115f9e3b00456d6dd8a4b` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/ucc |
| `uetr-event-reader@sha256:272634d97bd189ba887f121695e5f23f509651d1cd2cafb7a2cba4df6e27f1cb` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/uetr-event-reader |
| `ufg@sha256:732f79cded90fd1ea615f9bf23f753b6e2c015ffb2b6e9dfcafec90da397a687` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/ufg |
| `ull-module@sha256:f6a38dd9d212c0d01c1c35b8a63d794e8a6fcdc4fb7b6bc74211300d0630d458` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/ull |
| `ull:77.7.7@sha256:b436541c1b56322fb2abf9e629d5f7aac2169a64d149372ef66227e7b38fc093` | `tag+digest` | 1 | 1 | Always=1 | other=1 | korenet/ull |
| `umbrella-api@sha256:482084977ce2baec257916c4028cdffc1de9552eda7daa6b9375fae14ae8a420` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/umbrella-api |
| `umbrella-evidence-worker@sha256:c6c97c7cd3cbec70613cfc8c3ec56da12e351a13d04f8b0bd067a9a4c6f0e53a` | `digest-only (tagless)` | 1 | 1 | IfNotPresent=1 | other=1 | default/umbrella-evidence-worker |
| `umbrella-pdf-renderer:77.7.7@sha256:852132bac9bdf08d5edf11931e77cb8a7b34b6c1f23b4d5242b179d4bef9b495` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/umbrella-pdf-renderer |
| `umbrella-snapshotter:77.7.7@sha256:603a9a8597090a444760718fc7befdab185f49e30c001e6d362b779bfa63dc12` | `tag+digest` | 1 | 2 | IfNotPresent=1 | other=1 | default/umbrella-snapshotter |
| `universal-bridges:77.7.7@sha256:180eb58edb1c1269be231c21c42e9ec0fdf23505b7bc91f893adbd202a81dceb` | `tag+digest` | 1 | 1 | IfNotPresent=1 | bank-connector-bridge=1 | default/universal-bridges |
| `universal-core:77.7.7@sha256:461dc00f2264c42bebd6bff4c80eb1920a677cce306f76afddba7f9824b25469` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | universal-core/universal-core |
| `universal-onboarding@sha256:6bc81232c2300530fe9cb3839225b500a3d9900cc4629089b3e683b9f09e9a72` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/universal-onboarding |
| `usettl-site@sha256:3b563f067c7b4b22b463a9df99f4286f5eb017933bfb9f199df953e08c24b50a` | `digest-only (tagless)` | 1 | 2 | IfNotPresent=1 | other=1 | default/usettl-site |
| `validation@sha256:4b1f4cd53261de44dda61007636d77244512f2b9a9fbaaa720bea8350e800507` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/validation |
| `verify:77.7.7@sha256:a269060202e011610444967e4598ce26492877a88fe9105441331b600c3cb4fa` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/verify |
| `watchdog:77.7.7@sha256:92125ac9a108efca0798900c49044e02cfe45e5cf7887f2272951a309a4119ac` | `tag+digest` | 1 | 1 | IfNotPresent=1 | other=1 | default/watchdog |
| `watchtower-dashboard:77.7.7@sha256:d918b70b7b2cce50ff4f104337540adf6d537533031f35444368d47b3ef058ca` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/watchtower-dashboard |
| `wise-portal:77.7.7@sha256:9f4eea17aa5d9b2ed6d88eb4c6cdffba1c6c45d450a9db0d18fc4e9d0227acf2` | `tag+digest` | 1 | 1 | Always=1 | other=1 | default/wise |
| `wise-portal@sha256:4ce7ad9685d5a505710e82a19563e42dd9a32ccbfb363d50bf1266bc78adcbe3` | `digest-only (tagless)` | 1 | 1 | Always=1 | other=1 | korenet/korenet-akskoreneet-wise |

