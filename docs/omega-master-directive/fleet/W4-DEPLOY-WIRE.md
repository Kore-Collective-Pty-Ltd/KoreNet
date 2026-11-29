# W4-DEPLOY-WIRE — omega-engine deploy-surface remediation

Read-only cluster access + repo manifest edits only. No `kubectl apply`,
no git commit, no payment logic or runbook changes. Findings verified live
2026-11-24 session against `akskoreneet` (current context),
`aks-korenet-banks-southafricanorth`, `aks-korenet-banks-southeastasia`.

Chart under repair: `Infrastructure/helm/korenet-umbrella/charts/omega-engine`
(v7.7.7 — the release label on the live `omega-engine` deployment;
`Infrastructure/helm/korenet-umbrella/values.yaml` keeps the umbrella
subchart `enabled: false`, so the live release is a standalone install of
this chart). Pinned image confirmed: `korenetsacr.azurecr.io/omega-engine:0.2.0-full-caps`
(`charts/omega-engine/values.yaml:5`) — carries `/omega/scale-control/*`
endpoints per `KoreNet.OmegaEngine.Host/Program.cs:394-453`.

---

## 1. Scale-control instruction mount — WIRED IN CHART + PATCH

**What the code expects** (`KoreNet.OmegaEngine.Host/Program.cs:125-145`):
`Omega:ScaleControl:InstructionDirectory` env → `FileScaleInstructionStore`
scans `<dir>/*.json`, validates each against `ScaleInstructionValidator`,
fail-closed on missing dir / bad files. Default when unset:
`<contentRoot>/config/scale-control/instructions` → in-container
`/app/config/scale-control/instructions` (matches the existing
`/app/config/desired-state` DSM mount convention).

**Design decision — ConfigMap, not Secret, externally generated.** This
follows the established `omega-dsm-manifests` convention (patch comment,
`config/desired-state/omega-engine-livefeed-patch.yaml`): the corpus lives in
the repo, the ConfigMap is generated out-of-band, the chart references it by
name. Helm `.Files` cannot reach `config/scale-control/` from inside the
chart directory, and duplicating the corpus into the chart would create a
second source of truth. Instruction artifacts are human-authored intent
documents, never credentials — ConfigMap is correct; mount is `readOnly`.

**Files changed:**

| File | Change |
|---|---|
| `Infrastructure/helm/korenet-umbrella/charts/omega-engine/values.yaml` | New `scaleControl:` block — `enabled: true`, `instructionDirectory: /app/config/scale-control/instructions`, `instructionsConfigMap: omega-scale-control-instructions` |
| `Infrastructure/helm/korenet-umbrella/charts/omega-engine/templates/deployment.yaml` | Env `Omega__ScaleControl__InstructionDirectory` (guarded by `scaleControl.enabled`), `volumeMount` + `volume` `scale-control-instructions` → ConfigMap `omega-scale-control-instructions`, `readOnly: true` |
| `config/scale-control/build-scale-control-configmap.py` | **NEW** — emits the `omega-scale-control-instructions` ConfigMap manifest from `config/scale-control/instructions/*.json` (excludes `schema.json`, the script-gate schema, which is not an instruction artifact). Deterministic, PyYAML-optional. |
| `config/desired-state/omega-engine-livefeed-patch.yaml` | Strategic-merge patch extended with the same env/volumeMount/volume so live state keeps the wiring on re-apply; prereq comment updated |

**Render verification:** `helm template omega-engine .` → 6 docs, clean;
`helm lint` → 0 failed; `--set scaleControl.enabled=false` renders zero
scale-control references (clean opt-out). Generated ConfigMap output
validated as YAML; contains `SCALE-EXAMPLE-001.json` (the store will skip it
— it uses the *script-gate* schema, not `ScaleDownInstruction`; that is the
designed fail-closed warning path, see STUBS-RUNTIME B.3 schema split).

**Owner-applied remaining:**
1. `python config/scale-control/build-scale-control-configmap.py > cm.yaml && kubectl --context akskoreneet -n default apply -f cm.yaml`
2. `kubectl --context akskoreneet -n default patch deployment omega-engine --type=strategic --patch-file config/desired-state/omega-engine-livefeed-patch.yaml` (or `helm upgrade` once chart provenance is reconciled — see caveat)
3. New image rollout already pinned in chart (`0.2.0-full-caps`); live pod still runs `0.1.8` until owner rolls out (RB-OMEGA-ENGINE-IMAGE-ROLLOUT-001 lineage).
4. Re-verify `GET /omega/scale-control/instructions` → 200 and
   `/omega/scale-control/reports` after rollout.

**Caveat for owner:** the patch header says "chart source outside this
repo". The in-repo chart at the path above is version-matched (7.7.7) and
is the only omega-engine chart in the repo; if the live release was
packaged from a different source, the chart edits must be reconciled there
before `helm upgrade` — until then the patch file carries the wiring.

---

## 2. sea-southeastasia DSM context — MANIFESTS PREPARED (owner-applied)

**Live state verified:** secret `omega-engine-kubeconfig` (ns `default`)
carries exactly 2 contexts — `akskoreneet` (in-cluster tokenFile) and
`aks-korenet-banks-southafricanorth` (`dsm-observer` user, token). No
`aks-korenet-banks-southeastasia` context → `SNAPSHOT_UNAVAILABLE`.
Local kubeconfig HAS the context (server
`https://aks-korene-rg-korenet-banks-5ebb02-epiwsrx8.hcp.southeastasia.azmk8s.io:443`,
user `clusterUser_rg-korenet-banks-southeastasia_...` with client cert+key
— local-admin credential, NOT for the secret). Southeastasia cluster has
**no `dsm-observer` SA** (verified `get sa -A`); southafricanorth has
`korenet/dsm-observer` + ClusterRole/ClusterRoleBinding `dsm-observer`
(`apps/deployments` get/list/watch).

**Files created:**

| File | Contents |
|---|---|
| `config/desired-state/omega-engine-dsm-observer-sea-southeastasia.yaml` | ServiceAccount `dsm-observer` (ns `korenet`), ClusterRole `dsm-observer` (identical rules to southafricanorth), ClusterRoleBinding — verbatim replication of the live southafricanorth pattern |
| `config/desired-state/omega-engine-kubeconfig-sea-southeastasia.yaml` | Secret `omega-engine-kubeconfig` (ns `default`, `stringData.kubeconfig`) = current 2-context kubeconfig **plus** the southeastasia cluster (CA data embedded — public CA, verified against local kubeconfig), user `dsm-observer-sea`, context `aks-korenet-banks-southeastasia`. Both remote tokens are `__PLACEHOLDER__` — no live credential was copied into the repo. |

Both files YAML-parse clean; embedded kubeconfig parses with all 3 contexts.

**Owner-applied sequence** (documented in file headers):
1. Apply the RBAC manifest to `aks-korenet-banks-southeastasia`.
2. Mint token: `kubectl --context aks-korenet-banks-southeastasia -n korenet create token dsm-observer --duration=8760h` (or match how the southafricanorth token was issued).
3. Fill `__DSM_OBSERVER_TOKEN_SOUTHEASTASIA__` (and carry the existing southafricanorth token from the live secret into `__DSM_OBSERVER_TOKEN_SOUTHAFRICANORTH__`), then `kubectl --context akskoreneet -n default apply -f` the Secret manifest.
4. `rollout restart deployment/omega-engine`; confirm `dsm-bank-sea-southeastasia-v1` evaluates.

---

## 3. fnb-qa-harness 0/2 divergence — LIVE-STATE ISSUE, NO MANIFEST CHANGE

Manifest entry (`config/desired-state/cluster-sa-southafricanorth.korenet.json:219`):
`MinReplicas=2, MaxReplicas=2, Required=false`, `Baseline.knownDegraded`
points at `docs/mqsga/global-banking-discovery-gap-assessment-2026-11-02.md`.
This is the floor-2 redundancy assertion; the comparator correctly reports
drift.

Live check (`aks-korenet-banks-southafricanorth/korenet`): Deployment
`fnb-qa-harness` has 2/2 up-to-date replicas, image
`fnb-qa-harness:sql-latest`, pods Running 17d but **readiness probe 503**
(`x108917` failures) — pods are alive, never became Ready. `Required=false`
means the verdict stays DIVERGED-not-failed by design.

**Verdict:** target (2 ready) vs observed (0 ready of 2 running) is a
service/readiness defect in the harness — **not a manifest config error**.
No change made; remediation is a live-state investigation (probe endpoint,
deps via `kv-secrets` CSI `fnb-qa-harness-spc`), outside deploy-wire scope.

---

## 4. `dsm-global-core-v1` — structural, out of scope

`ScopeKey: "global"` cannot map to a kubectl context in
`KubectlActualStateSnapshotSource` — needs a scope→context mapping in code
or a manifest rescope. Not touched (code change, not deploy surface).

---

## Render / validation summary

- `helm template` + `helm lint` on the omega-engine chart: PASS (6 docs,
  0 lint failures, opt-out path clean).
- `python config/scale-control/build-scale-control-configmap.py`: PASS,
  valid ConfigMap YAML.
- All touched/new YAML files parse under `yaml.safe_load` (multi-doc where
  applicable); embedded kubeconfig parses with 3 contexts.
- Cluster access used read-only throughout (`get`/`describe`/`auth can-i`);
  secret *values* were decoded only to enumerate context names/structure —
  no token material written to the repo.
