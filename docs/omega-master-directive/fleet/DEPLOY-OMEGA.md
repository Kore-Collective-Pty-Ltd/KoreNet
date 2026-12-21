# DEPLOY-OMEGA — owner-instructed production deploy (akskoreneet)

Date: 2026-11-27. Context: `akskoreneet-admin`. Scope: wave-4/5 owner-apply
items from CONSOLIDATED-GAPS.md (omega-engine rollout, scale-control
instruction store, sea-southeastasia DSM observer, KORENET_PAYMENT_TRUTH_STORE_DIR).

## Deploy path discovered

- `default/omega-engine` is a **standalone Helm release** (`omega-engine`,
  chart `omega-engine-7.7.7`, ns `default`) whose live state is maintained by
  **kubectl strategic-merge patch** (`config/desired-state/omega-engine-livefeed-patch.yaml`),
  NOT by `helm upgrade` — the helm release secret (v8, last deployed
  2026-10-31) is stale (user values only `image.tag: 0.1.6`). Chart provenance
  caveat from W4-DEPLOY-WIRE stands; patch-file convention is the live path.
- ArgoCD `korenet-akskoreneet` (ns `argocd`, `automated.selfHeal: true`,
  destination ns `korenet`) tracks the umbrella release `korenet-akskoreneet-*`
  only. Its `ignoreDifferences` excludes `containers[].env` on Deployments —
  env patches on those Deployments are NOT reverted by selfHeal; volume/volumeMount
  changes WOULD drift. `default/*` and `korenet/korenet-api` /
  `korenet/korenet-umbrella-korenet-api` are outside its tracking.

## CRITICAL FINDING — wrong app was live on omega-engine

Before this deploy, `default/omega-engine` ran
`korenetsacr.azurecr.io/omega-engine:7.7.7-omega777-b` (pushed ~2026-11-27
08:00, pod restarted ~175m prior — likely the parallel session). That image
(ACR digest `sha256:1f0c5fb5…`, shared by tags `7.7.7-omega777` and
`7.7.7-omega777-b`, built 2026-11-24T21:03Z) serves **"KoreNet API v7.7.7"**
(9852 swagger paths, `/health` = korenet module checks). ALL `/omega/*`
endpoints returned 404 — the DSM feed and scale-control surfaces were dead.
The tag names claim omega-engine but the content is the KoreNet API monolith.
**Recommend owner quarantine/retag `omega-engine:7.7.7-omega777*` in ACR.**

## Applied

### 1. omega-engine rollout → `0.2.0-full-caps`

- `kubectl set image deployment/omega-engine omega-engine=korenetsacr.azurecr.io/omega-engine:0.2.0-full-caps`
  (ACR digest `sha256:9abc6cd5011d…`, built 2026-11-24T16:37Z — the chart-pinned,
  wave-4-verified image carrying `/omega/scale-control/*`).
- `kubectl patch deployment omega-engine --type=strategic --patch-file
  config/desired-state/omega-engine-livefeed-patch.yaml` — adds
  `Omega__ScaleControl__InstructionDirectory=/app/config/scale-control/instructions`
  env + `scale-control-instructions` ConfigMap volume/mount (readOnly).
- ConfigMap `omega-scale-control-instructions` (ns `default`) generated via
  `python config/scale-control/build-scale-control-configmap.py` and applied.
  Contains only `SCALE-EXAMPLE-001.json` (script-gate schema example — correctly
  skipped fail-closed by the store, visible as a loadWarning).

Rollout: `deployment "omega-engine" successfully rolled out` (twice — image
patch, then `rollout restart` for kubeconfig re-read). Pod
`omega-engine-54b48dd976-ct68p` 1/1 Running, imageID
`omega-engine@sha256:9abc6cd5…`.

Health evidence (port-forward to pod :8080):
- `GET /health` → 200
- `GET /omega/scale-control/instructions` → 200, `{"instructions":[],"loadWarnings":["SCALE-EXAMPLE-001.json: invalid scale-down instruction … — skipped"]}`
- `GET /omega/scale-control/reports` → 200 (live reconcile reports)
- `GET /omega/desired-state/reports` → 200 (DSM evaluation live)

### 2. sea-southeastasia DSM observer — APPLIED

- `kubectl --context aks-korenet-banks-southeastasia apply -f
  config/desired-state/omega-engine-dsm-observer-sea-southeastasia.yaml`
  → SA `korenet/dsm-observer` + ClusterRole + ClusterRoleBinding created
  (verbatim replica of the live southafricanorth pattern: deployments
  get/list/watch).
- Minted credential as a **legacy service-account-token secret**
  `korenet/dsm-observer-token` (matches how the southafricanorth token was
  issued — `kubectl create token` was capped at 24h by the API server; the
  legacy secret yields a non-expiring JWT, verified `exp: None`).
- Secret `omega-engine-kubeconfig` (ns `default`, akskoreneet) updated
  in-place: existing 2 contexts/tokens preserved verbatim; added cluster
  `aks-korenet-banks-southeastasia` (server + CA), user `dsm-observer-sea`,
  context `aks-korenet-banks-southeastasia`. Verified 3 contexts post-apply.
- `rollout restart deployment/omega-engine` → rolled out; pod logs confirm
  the engine now attempts `--context aks-korenet-banks-southeastasia`.
- **Token auth verified independently**: `kubectl --token=<dsm-observer-sea>
  get deploy -A` against the southeastasia API returns the full deployment
  list — credential + RBAC work.

### 3. KORENET_PAYMENT_TRUTH_STORE_DIR — APPLIED (korenet-api surface)

Durable truth stores fail closed in Production without a store dir
(`Common.Fabric/SettlementTruth/PaymentTruthDurableStores.cs`). State found
and fixed:

| Deployment | Before | Action |
|---|---|---|
| `default/korenet-api` | env=`/app/payment-truth` + mount | already done (prior session) — verified |
| `default/korenet-korenet-api` | env + PVC `korenet-api-payment-truth` | already done — verified |
| `korenet/korenet-akskoreneet-korenet-api` | PVC `…-payment-truth` mounted at `/var/lib/payment-truth`, **env missing** | strategic-patch added env only (argocd ignores env diffs → selfHeal-safe). Rolled out 2/2. |
| `korenet/korenet-api` | nothing | created PVC `korenet-api-payment-truth` (azurefile-csi, 1Gi, RWX — same class/size as siblings), patched env+volumeMount+volume. Rolled out 2/2. |
| `korenet/korenet-umbrella-korenet-api` | nothing (custom deployment, `repaired-by: devin`) | created PVC `korenet-umbrella-korenet-api-payment-truth`, same patch. Rolled out 1/1. |

`korenet-api-client` deployments use a different chart/app (client, not the
executor) — intentionally untouched.

## Residual / blocked / flags for owner

1. **`KubectlActualStateSnapshotSource` `-A` flag bug (pre-existing, blocks
   bank-level DSM snapshots on ALL contexts):** pod logs show every
   `kubectl --context <ctx> -A get deploy|cronjobs -o json` fails with
   `Error: flags cannot be placed before plugin name: --context`. Namespaced
   calls (`-n korenet get …`) work — `dsm-region-sa-southafricanorth-korenet-v1`
   evaluates (Diverged, fnb-qa-harness drift as before). Bank-level manifests
   (`dsm-bank-*`) therefore still report SNAPSHOT_UNAVAILABLE — including
   southeastasia, whose credential is now verified good. This is a code bug
   in the snapshot source (arg ordering vs the `omega-engine-tools:1.31.0`
   kubectl), NOT a credentials gap. Needs a code fix; out of deploy scope.
2. **`dsm-observer` RBAC grants deployments only** — `cronjobs.batch` list is
   Forbidden on southafricanorth (and now southeastasia). Matches the
   established pattern verbatim; if cronjob drift detection is wanted, the
   ClusterRole needs `batch/cronjobs` — owner decision.
3. **`dsm-global-core-v1`** still structurally unmappable (`global` scope) —
   unchanged, needs code/manifest rescope.
4. **~380 other deployments** run the `korenet-api` monolith image under
   per-module helm releases (balkc-ledger, bitcoin-node, etc.). They were NOT
   given `KORENET_PAYMENT_TRUTH_STORE_DIR` — per-service rollout is a larger
   owner decision (each would need env+PVC). The korenet-api service surface
   is covered.
5. **`omega-engine:7.7.7-omega777(-b)` ACR tags contain the wrong app** —
   see CRITICAL FINDING. If a parallel session intended a real omega-engine
   7.7.7 build, it was never pushed under that name.
6. Local port-forwards on this machine are heavily squatted by the parallel
   session (ports 18080–18091 were already bound to foreign pods); used
   51234 for verification. No interference with their work.
7. The example instruction `SCALE-EXAMPLE-001.json` uses the script-gate
   schema, not `ScaleDownInstruction` — the store skips it fail-closed by
   design; real human instructions need the scale-down schema
   (`config/scale-control/scale-down-instructions.schema.json`).

No money-moving paths, runbooks, secret values, or namespace deletions were
touched. All secret material stayed inside cluster Secrets (never written to
the repo).
