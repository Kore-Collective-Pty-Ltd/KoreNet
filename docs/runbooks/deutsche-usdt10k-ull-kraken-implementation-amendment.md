# Amendment — RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001 implementation + ULL endpoint repair

Companion to `docs/runbooks/deutsche-bank-usdt10k-ull-kraken-sovereign.md`.
Branch `feat/deutsche-usdt-ull-preflight`. **Nothing in this amendment authorizes,
unblocks, or executes anything. No funds or crypto move.**

## 1. What was implemented

| Artifact | Change |
| --- | --- |
| `runbooks/RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001.py` | New executable implementation. dryRun-first (DEFAULT), confirmation-phrase gate, execution-intent validation, NO_INTERNAL_MINT forbidden-parameter refusal, read-only preflight with sealed evidence pack, fail-closed 3-phase execute path (vault draw → ULL bridge anchor/sync/bridge/reconcile/broadcast → Vale/Kraken credit) with STOP_ON_FIRST_FAILURE and zero automatic retry of ambiguous financial operations. |
| `infra/mcp-watchdog/servers/runbook-mcp.js` | Catalog entry for the runbook now carries `scriptPath` + `parametersSchema` (dryRun default **true**; execute additionally requires `execute:true`, `dryRun:false`, `approvedExecution:true`). |
| `tests/test_rb_deutsche_usdt10k_ull_kraken_001.py` | Offline harness (no network): phrase gate, paraphrase rejection, forbidden params, intent validation, dry-run zero-submission proof (asserts zero POSTs), ambiguous-outcome classification matrix, refusal-vs-ambiguity distinction, phase isolation / STOP_ON_FIRST_FAILURE, preflight-abort proof. |

### Execution-intent contract

`executionIntentObject` is mandatory in parameters:

```json
{ "runbookId": "RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001",
  "requestedAction": "TRANSFER_USDT10K_DEUTSCHE_VAULT_TO_KRAKEN_VIA_ULL" }
```

### What dry-run proves

- exact confirmation phrase present (no paraphrase);
- no forbidden outcome-writing parameters;
- sovereign evidence artifacts present/valid (currently **FAIL — artifacts missing locally**);
- pairing `KORE-PAIR-KRAKEN-DEUTSCHE-001` ACTIVE/PRODUCTION, correct vault id, USDT supported, withdrawal key label matches config (`Ak`);
- ULL bridge health/readiness evaluated — **FAIL if `ullReachable:false` or degraded** (currently the case until the endpoint repair is deployed);
- Kraken secret **existence** verified by name-listing only (values never read);
- source vault balance read attempted with fleet JWT — 401/unverifiable is reported honestly as UNVERIFIABLE, never faked;
- **zero state-changing submissions** — proven in tests: not one POST is issued in dry-run.

Overall dry-run status is `DRY_RUN_COMPLETE` only when every gate PASSes;
UNVERIFIABLE is explicitly not PASS.

## 2. ULL endpoint repair decision

**Root cause:** `_cluster_patches/korenet-api-blockchain-withdrawal-env.json` (ops patch)
introduced `UniversalLedger__Endpoint=http://korenet-akskoreneet-ull.korenet.svc:80` — a
guessed helm-release-style name. The ULL release is named `ull` with
`fullnameOverride: ull` (`Infrastructure/helm/korenet-umbrella/charts/ull/values.yaml`), so
**no `korenet-akskoreneet-ull` service ever existed**. Because
`UniversalBlockchainLedgerBridgeService.cs` (line ~970) resolves
`UniversalLedger:Endpoint` **first**, this stale value shadowed both the correct
`ULL_ENDPOINT=http://ull.korenet.svc:80` env entry and the code default of the same value.

**Chosen repair: option (a) repoint the env value** to `http://ull.korenet.svc:80` — no new
cluster object needed. Evidence that `ull.korenet.svc` is the canonical target:
code default (`UniversalBlockchainLedgerBridgeService.cs`), existing `ULL_ENDPOINT` env in
the same deployment, `docs/ops/ull-deployment-2026-05-21.md` ("`ull.korenet.svc:80`
configured"), and the replicated service spine export
`Infrastructure/k8s/regional-spine/westus2/k-svc-ull.yaml` showing the `ull` ClusterIP
service in namespace `korenet`. Option (b) (adding an ExternalName for a helm-name that no
workload produces) would institutionalize a naming mistake.

### Per-file decision

| File | Decision | Reason |
| --- | --- | --- |
| `Infrastructure/helm/korenet-umbrella/charts/korenet-api/values.yaml` | **FIXED** (source of truth) + comment | Helm source generating the deployment env. |
| `Infrastructure/k8s/live-export-korenet-api-default.yaml` | **FIXED** + explicit annotation | Hand-maintained recovery reference (its own header: the deployment "had NO source of truth and could not be recreated"). It is a recreation source, not an automated snapshot — leaving the bad value would recreate the bug on any restore. The annotation records the divergence from the still-broken live state. |
| `deploy/modular-api/korenet-workers-deploy.yaml` | **FIXED** | Hand-written source manifest (no server-side export markers — no `creationTimestamp`/`resourceVersion`/`uid`). |
| `_cluster_patches/korenet-api-blockchain-withdrawal-env.json` | **FIXED** | The patch that introduced the bug; re-running the repair script must never re-introduce it. |
| `Scripts/repair_and_probe_blockchain_withdrawal_readiness.ps1` | **FIXED** | Probe URL now checks the canonical endpoint. |
| `Infrastructure/helm/korenet-umbrella/rendered.yaml` | **FIXED** (single line) | Checked-in `helm template` render output; aligned so the snapshot matches the fixed source. Ideally regenerated with helm at deploy time. |
| `deploy/staging/prod-deploy.yaml` | **NOT EDITED** | `kubectl export`-style live dump (`creationTimestamp`, `resourceVersion`, `uid` present, incl. embedded JSON blobs) — a generated snapshot, not source. Will be superseded when the repaired config is deployed. |
| `deploy/staging/prod-ns-korenet.yaml` | **NOT EDITED** | Same — live export. |
| `_all_ingresses*.json`, `deploys_inv.json`, `mf*.json`, `artifacts/dlq-archive/*` | **NOT EDITED** | Data captures / archives. |

## 3. What remains before any live execution (NOT done here)

1. **Endpoint repair deployment + verification.** The fixed values are config artifacts
   only — nothing was applied to the cluster. Required: deploy the corrected
   `UniversalLedger__Endpoint` to the live `default/korenet-korenet-api` (and
   `korenet-workers`) deployments, roll out, then verify
   `GET /api/v1/universal-ledger/blockchain-bridge/readiness` reports `ullReachable:true`,
   non-degraded. Until then the ULL bridge preflight gate correctly FAILs.
2. **Sovereign evidence regeneration.** The three artifacts
   (`deutsche-bank-SOV-RESUME-ALL-20260521.json`, `full-onboard-SOV-RESUME-ALL-20260521.json`,
   `global-SOV-RESUME-ALL-20260521.json`) are missing locally and must be regenerated or
   restored through the sovereign evidence pipeline — they cannot be fabricated.
3. **Fleet-JWT balance verification.** The source vault aggregated-balance read currently
   returns 401 without a valid fleet JWT. An operator with working JWT resolution
   (`Scripts/korenet_production_jwt.py` secret chain: env → kubectl `korenet-secrets` →
   Key Vault `koreconfigsa`) must produce a PASS before execute mode can leave the gate —
   execute aborts on anything less than PASS by design.
4. **Approval envelopes.** Live execution still requires: the exact confirmation phrase
   from an authorized operator, `approvedExecution:true`, complete signers
   (`bryan-maiden`, `general-benjii`), PNR/go-live posture per AGENTS.md, and a fresh
   `correlationId` (never reused from a failed attempt).
5. **Kraken withdrawal key confirmation.** The label (`Ak`) must be re-confirmed against
   Kraken-side pre-approved withdrawal keys at execution time; config drift is a hard gate.
6. **Governed executor registration.** The MCP catalog entry is wired; the runbook should
   also be registered in the governed executor catalog so `runbooks_execute` emits the
   correlated audit/event record and Teams alert automatically (closing the automation
   gap noted in the runbook doc Step 1/Step 11).

**No automatic reversal exists.** Any compensating transfer requires a new runbook and a
new confirmation phrase.
