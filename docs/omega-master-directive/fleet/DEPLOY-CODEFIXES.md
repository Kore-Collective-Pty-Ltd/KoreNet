# DEPLOY-CODEFIXES — deploy-chain code bugs + ArgoCD lever evaluation

Date: 2026-12-01 (repo HEAD 37d0f59af6, branch `feat/kcm1-payroll-readiness-runbook`)
Agent: deploy subagent (owner instruction: "continue to complete and deploy")
Status: **fixes 1+2 applied in working tree (UNCOMMITTED — left for parent); lever 3 evaluated — DO-NOT-EXECUTE-AS-PLANNED, correct chain documented below.**

---

## Fix 1 — `KubectlActualStateSnapshotSource` invalid kubectl arg order — FIXED

**File:** `KoreNet.OmegaEngine/DesiredState/ActualStateSnapshotSource.cs` (lines 55–62)

**Bug:** both kubectl invocations were built as:

```
kubectl --context <ctx> -A get deploy -o json
kubectl --context <ctx> -A get cronjobs -o json
```

`-A`/`--all-namespaces` is **not** a persistent/global kubectl flag. When a
non-global flag appears before the command verb, kubectl's plugin-resolution
path rejects the invocation with `flags cannot be placed before plugin name` —
every bank-level DSM snapshot failed closed to `SNAPSHOT_UNAVAILABLE`.

**Fix applied:** verb-first ordering, all flags after the verb:

```
kubectl get deploy   -A|-n <ns> -o json --context <ctx>
kubectl get cronjobs -A|-n <ns> -o json --context <ctx>
```

**Sibling audit:** these were the only two invocations in the class/file. A
repo-wide sweep (`git grep 'kubectl --context'`) shows shell/PowerShell scripts
using `kubectl --context X <verb> …` — `--context` *is* a global flag so that
ordering is valid; none of them place `-A`/non-global flags pre-verb. No
further changes needed.

**Verification:** `dotnet build` is auto-denied in this background agent —
static review only. The edit is a pure string/reordering change inside existing
interpolated strings; no API surface touched. Parent should run
`dotnet build KoreNet.OmegaEngine` + `KoreNet.OmegaEngine.Tests` before commit.
NOTE: `DesiredStateEvaluationWorkerTests.cs` references this class — check for
assertions on argument ordering in the fake kubectl harness.

---

## Fix 2 — `CustomerLayerSettlementsController` selects non-existent columns — FIXED

**File:** `KoreNet.API/Controllers/CustomerLayerSettlementsController.cs` (query at ~line 134)

**Bug:** the live-ledger query selected `corridor`, `reference`,
`recon_status`, `completed_at` — none of which exist in the live SQL Server
table `[fabric].[settlement_transactions]` (authoritative DDL:
`db/azure-sql/010_consolidated.sql` lines 4357–4386). The query threw on every
call, `TryLoadFromLedgerAsync` failed soft, and the endpoint *always* served
the registry fallback while advertising itself as live-first.

**Live schema columns (010_consolidated.sql):** `id, payment_id, status,
gl_posted, amount, currency, customer_id, customer_name, bank_name, bank_swift,
vault_id, settlement_reference, uetr, account_number, branch_code, gl_account,
description, metadata, created_at, settled_at, posted_at, reconciled_at,
last_error, retry_count, row_version, settlement_status`.

**Choice: non-schema-change fix** (per directive preference). No migration
added. Semantic mapping onto existing columns:

| response key   | source |
|---|---|
| `reference`    | `settlement_reference` |
| `recon_status` | derived: `CASE WHEN reconciled_at IS NOT NULL THEN 'RECONCILED' ELSE 'UNRECONCILED' END` |
| `completed_at` | `COALESCE(settled_at, posted_at)` |
| `status`       | `COALESCE(settlement_status, status)` — `settlement_status` is nullable `nvarchar(max)` in DDL; `status` is the proven operational column (see `PaymentRecoveryController.cs` raw queries) |
| `corridor`     | **dropped** — no corridor column exists on the live ledger; the key was never real data. Downstream consumers never received it (the query always threw), so nothing regresses. |

Also widened the WHERE to include `'COMPLETED'`/`'SETTLED'` (uppercase forms
present in the live status vocabulary per `PaymentRecoveryController`) and
fixed ORDER BY to `COALESCE(settled_at, posted_at, created_at)`.

**Verification:** static review only (dotnet auto-denied). Parent: `dotnet build KoreNet.API`.

---

## Lever 3 — ArgoCD `korenet-akskoreneet` OutOfSync @ f4b9d71 — EVALUATED, NOT EXECUTED

### Facts established

- App source: `github.com/Kore-Collective-Pty-Ltd/KoreNet.git`, path
  `Infrastructure/helm/korenet-umbrella`, `targetRevision: f4b9d71fa9f491647daf558dfc5daed9a8d0584e` (pinned sha, ~34 days old).
- syncPolicy: `automated.selfHeal: true`, **prune NOT set** — syncs never delete
  live resources. syncOptions include `ServerSideApply=true, Force=true,
  RespectIgnoreDifferences=true`. Broad ignoreDifferences already cover
  Deployment env/image/probes/nodeSelector.
- **The Application is owned by ApplicationSet `korenet-umbrella-multicluster`
  — patching the Application's targetRevision is futile; the ApplicationSet
  controller reverts it. The lever is the ApplicationSet template**
  (`spec.template.spec.source.targetRevision`, currently the same sha).
  Blast radius of the appset is small: its generator list contains exactly one
  cluster (`akskoreneet`/eastus).
- `f4b9d71` is on `origin/main` (merge of PR #8671).
- **Chart diff `f4b9d71..origin/main` under `Infrastructure/helm/korenet-umbrella`:
  ZERO files.** Repointing targetRevision to current `origin/main`
  (`73b91c216e`) is a **no-op in desired state** — it neither fixes the
  OutOfSync nor deploys anything. The deploy-chain assumption "update
  targetRevision to current HEAD" does not work because the content to deploy
  is not on main.
- The content to deploy is exactly **one unpushed commit** on the local feature
  branch: `37d0f59af6` "deploy: omega-engine rollout, wave-26 SQL migrations,
  truth-store drift fix" (owner-authored). Its own message states the
  truth-store PVC/env is **already live** and the commit "aligns helm chart to
  live state" — i.e. the OutOfSync drift is intentional manual truth-store work
  in the cluster, and the git-side alignment is what needs deploying.
- The feature branch is **stale**: 1 commit ahead, **84 commits behind** main.
  `git merge-tree` shows **real merge conflicts** in exactly the deploy-critical
  files: `charts/korenet-api/templates/payment-truth-volume.yaml`,
  `charts/korenet-api/values.yaml` (and deployment template). Main has since
  acquired overlapping truth-store/PNR-persistence work (`pnrStatePersistence`
  block, `Teams__ApprovalPersistence__ExpectedDatabase` env) that the branch
  lacks; the branch adds `paymentTruth.existingClaim/mountPath/accessMode`
  alignment main lacks. **Conflict resolution is a semantic release decision
  (which truth-store shape is authoritative), not a mechanical merge.**
- The 888-line deletion bulk in a naive `f4b9d71..HEAD` chart diff is an
  artifact of branch divergence (main-only work appearing as deletions), not
  intentional removals. With prune off it would have no live effect either way.

### Why not executed

1. Repointing at `origin/main` HEAD — the only pushed, fast-forward target —
   changes nothing (zero chart diff). Useless.
2. Deploying the real content requires: push branch → merge to main **with
   manual conflict resolution in payment-truth chart files** → push main →
   patch ApplicationSet template → sync. The conflict resolution decides
   production truth-store shape (existingClaim binding, mount paths, whether
   main's pnrStatePersistence env survives). Wrong resolution risks a rolling
   restart of production `korenet-api` mounting the wrong/no PVC —
   `PaymentTruthStores` fails closed without it, i.e. payments halt. This is
   genuinely risky and a release decision, not a lever-pull.

### Recommended chain for parent/owner

1. `git checkout feat/kcm1-payroll-readiness-runbook && git merge origin/main`
   (or rebase) — resolve conflicts in `payment-truth-volume.yaml`,
   `korenet-api/values.yaml`, `korenet-api/templates/deployment.yaml` keeping
   **both** main's pnrStatePersistence additions **and** the branch's
   existingClaim/mountPath truth-store alignment (they are complementary; the
   conflicts are textual overlap, not semantic opposition — verify).
2. Push branch + PR/merge to main (owner's release authority).
3. Patch the ApplicationSet, not the Application:
   `kubectl patch applicationset korenet-umbrella-multicluster -n argocd --type json
    -p '[{"op":"replace","path":"/spec/template/spec/source/targetRevision","value":"<main-sha>"}]'`
   — or better: use `main` as targetRevision so future pins aren't needed.
4. Sync surface at that point is: payment-truth PVC rendering (additive),
   korenet-api deployment volume alignment (rolling restart, converging git to
   already-live state) — non-destructive, prune-off means no deletions.
5. Alternatively: since the live cluster already has the truth-store state
   manually applied, the cheapest correct path may be chart-alignment-only with
   no expected live delta post-sync (OutOfSync clears). Verify with
   `argocd app diff` after repointing before syncing.

---

## Files changed (UNCOMMITTED — for parent to review/commit)

- `KoreNet.OmegaEngine/DesiredState/ActualStateSnapshotSource.cs` — kubectl verb-first arg order (both invocations) + explanatory comment
- `KoreNet.API/Controllers/CustomerLayerSettlementsController.cs` — live-ledger query restricted to real columns with semantic mapping

No other files touched. No commits made. edge-nodes/bank-* namespaces untouched.
