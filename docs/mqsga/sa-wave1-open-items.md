# SA Wave-1 — Open Items (No Mutation Runbook Authored)

Cluster: `aks-korenet-banks-southafricanorth` — namespace `korenet` unless noted.
Status: **owner review required.** These items were deliberately NOT given
mutation runbooks in the wave-1 set because the diagnosis is incomplete or the
correct remediation is not yet clear. They are documented here for the owner.

Companion proposals (authored, not executed):

- `config/runbooks/RB-SA-BANKING-MODULE-IMAGE-RESTORE-001.yaml`
- `config/runbooks/RB-SA-IMAGE-RESTORE-WAVE-001.yaml`
- `config/runbooks/RB-SA-FNB-SIDECAR-REMOVAL-001.yaml`
- `config/runbooks/RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001.yaml`

---

## 1. `genesis-reconcile` — pod stuck ContainerCreating > 3 days

**Symptom:** Pod exists, never reaches Running. Not a crash loop — the container
image is never started.

**Likely causes (unverified):**

- Volume mount failure — PVC unbound, missing CSI driver object, or an
  AzureFile/disk mount that cannot attach (multi-attach or missing resource).
- Missing Secret/ConfigMap referenced by a volume or `envFrom` (a mount that
  is `optional: false` blocks kubelet setup indefinitely).
- Image pull stall — would normally surface `ErrImagePull`/`ImagePullBackOff`,
  but a wedged pull or missing pull secret can leave it in ContainerCreating.
- Node-level: pod scheduled onto a node without the required CSI driver, or
  stuck on a cordoned/degraded node.

**Needed before a runbook can be proposed:** read-only diagnosis —
`kubectl describe pod`, `kubectl get pod -o json` (volume list, conditions,
events), PVC status, and node health. ContainerCreating > 3d points hardest at
volume/secret mounting; the exact missing object decides the fix.

**Risk note:** `genesis-reconcile` is a reconciliation workload — do not restart
or delete it blindly; confirm it is not holding in-flight reconciliation state
before any pod deletion is proposed.

## 2. `korenet-umbrella-korechain-blockscout-frontend` — 0/1

**Symptom:** Deployment wants 1 replica, zero ready.

**Unknowns:** which container is failing and why — image, config, upstream
`blockscout` backend dependency, probe misconfiguration, or resource limits.
No repo-side manifest/values entry was confirmed as the pin source during
triage; the intended image must be established from the korenet-umbrella chart
or the owning team's canonical spec before a restore can be proposed.

**Needed:** `kubectl describe` + pod logs + the chart's expected image and env.
If it is the same `pattern-hotfix` wrong-image pattern as items 2-4, it joins
the next image-restore wave once the canonical image is confirmed.

## 3. `fnb-qa-harness` — 0/2

**Symptom:** Deployment wants 2 replicas, zero ready.

**Unknowns:** QA/test workload — failing containers, image, or dependency on
the broken workloads above (e.g. it may probe `fnb-agent-node`, which is
crash-looping due to the unauthorized `bank-agent-node` sidecar — see
RB-SA-FNB-SIDECAR-REMOVAL-001). It may recover on its own once wave-1 restores
land.

**Needed:** dependency map and pod logs before proposing a mutation. If it is
purely a downstream symptom, no runbook is required at all — verify after
wave-1 execution.

## 4. Cross-cluster duplicate: `fnb-agent-node` sidecar on `akskoreneet`

The same unauthorized `bank-agent-node` sidecar exists on the `akskoreneet`
cluster's `fnb-agent-node` Deployment. RB-SA-FNB-SIDECAR-REMOVAL-001 targets
`aks-korenet-banks-southafricanorth` only, by design. A follow-up runbook bound
to the `akskoreneet` context is required — flagged here so it is not dropped.

## 5. `korenetsacr-secret` credential material (contingent)

RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001 restores the `imagePullSecrets` reference
but **fails closed** if `korenetsacr-secret` itself is absent/malformed —
provisioning registry credentials is a credential-material operation requiring
Key Vault/ACR-derived material and an owner decision (vault-synced secret
provision runbook vs. manual re-apply). Owner decision needed only if the
diagnostic phase reports `SECRET_MATERIAL_REQUIRED`.

## 6. Provenance question: `korenet-api:pattern-hotfix-7.9.35` / `sql-latest`

Items 1-4 all trace to live mutations off manifest — `pattern-hotfix-7.9.35`
on three workloads and `sql-latest` on banking-module. Worth an owner question:
who applied these, is this expected GitOps/Argo drift (several handlers refuse
Argo-owned deployments), and should Argo `selfHeal`/`syncPolicy` be tightened
to prevent future manual pod-template edits.
