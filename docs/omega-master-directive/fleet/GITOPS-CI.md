# GITOPS-CI — Human-Only Scale-Down + Money-Runbook Contract Gate

Fleet agent: **GITOPS-CI** (under Benjii Prime)
Script: `Scripts/verify_scale_targets.py`
CI wiring: `.github/workflows/gitops-contract.yml` → step
*“Verify human-only scale-down and money-runbook contract”*
Tests: `tests/test_verify_scale_targets.py`

## What it enforces

### 1. Human-only scale-down

Changed Kubernetes/Helm manifests in a PR are scanned for replica knobs
(`Deployment`/`StatefulSet`/`ReplicaSet` `spec.replicas`, HPA
`spec.minReplicas`, KEDA `ScaledObject` `spec.minReplicaCount`, and the same
key names inside Helm values / ARM JSON documents; Helm templates are scanned
line-wise for literal values). The run **fails** when:

| Rule | Behaviour |
|---|---|
| `scale.human-only-scale-down` | A `replicas`/`replicaCount`/`desiredReplicas` value is *reduced* below the replica floor (default **2**) with no matching in-force human instruction artifact. |
| `scale.min-replicas-floor` | Any `minReplicas`/`minReplicaCount` in a touched manifest is below the floor. No instruction can authorise a sub-floor autoscaler floor. |
| `scale.scale-to-zero` | `replicas: 0` / `minReplicas: 0` is introduced (new manifest or a drop from `>0`). Never permitted via PR — even a `decommission` instruction does not authorise a *manifest* that leaves a workload at zero; decommission removes the workload. |
| `scale.unparseable` / `scale.unreadable` | A touched manifest cannot be parsed or read (Helm templates with `{{ }}` fall back to literal line-scan instead). |
| `scale-control.instruction-schema` | Any `config/scale-control/instructions/*.json` fails validation — fail closed. |

Baseline for “reduced” is `git merge-base <base> HEAD`; the PR workflow passes
`github.event.pull_request.base.sha`. `fetch-depth: 0` is set on checkout —
required for the diff and the `git show <base>:<path>` reads.

### 2. Money-runbook contract (no shadow default)

Every `config/runbooks/*.yaml|yml` whose contract declares `movesMoney: true`
must hold the **executable live posture** (owner directive):

| Field | Required | Control on violation |
|---|---|---|
| `observeOnly` | `false` | `runbook.shadow-default` (missing → `runbook.missing-field`) |
| `dryRunByDefault` | `false` | `runbook.shadow-default` (missing → `runbook.missing-field`) |
| `dryRunDefault` (legacy alias) | `false` if present | `runbook.shadow-default` |
| `shadowModeOnly`, `mode`/`defaultMode` = shadow/dry-run | absent/not set | `runbook.shadow-default` |
| `pnrPreflightRequired` | `true` | `runbook.gate-disarmed` / `runbook.missing-field` |
| `approvalEnvelopeRequired` | `true` | `runbook.gate-disarmed` / `runbook.missing-field` |
| `executionIntentRequired` | `true` | `runbook.gate-disarmed` / `runbook.missing-field` |

## Instruction artifacts

`config/scale-control/instructions/*.json` — both recognised formats are
validated and may authorise a below-floor `replicas` reduction:

* **`sdi-*` reconciler schema** — `scale-down-instructions.schema.json`:
  `instructionId` (= filename stem), `issuedBy{humanIdentity,authority}`
  (must be a *human* identity — `agent:*`, `svc-*`, `automation`, `hpa`, CI
  identities are rejected), `authenticatedBy`,
  `scope{kind,namespace,selector}` (workload selector or `*`),
  `requestedReplicas` (must be ≤ the post-change count), `issuedAt`,
  `reason`, `expiresAt|null`, `status`. Only `issued`/`active` status
  authorises; `expired`/`restored`/`revoked` and lapsed artifacts are
  retained as audit records but bind nothing.
* **`SCALE-*` script-gate schema** — `instructions/schema.json` (same format
  `Scripts/scale_instruction_gate.py` enforces for scripts):
  `schemaVersion: 1`, `issuedBy{upn|objectId|name}`, `issuedAtUtc`,
  `expiresAtUtc`, `action ∈ {suspend, scale-down, decommission, reclaim}`,
  `targets[{kind,namespace,name}]`, `approval{method,reference}`.

`*-EXAMPLE-*` artifacts are inert templates and never authorise. Expired,
terminal-status and malformed artifacts are either inert or produce
`scale-control.instruction-schema` findings — they can never silently pass.

## Usage

```bash
# CI mode — diff PR against its base
python Scripts/verify_scale_targets.py --base-ref origin/main

# Explicit file list (absolute checks only — no baseline, so no diff rules)
python Scripts/verify_scale_targets.py --files deploy/k8s/api/dep.yaml

# Whole-repo sweep (absolute checks only)
python Scripts/verify_scale_targets.py --all

# Policy knobs
python Scripts/verify_scale_targets.py --base-ref origin/main --replica-floor 3
KORENET_REPLICA_FLOOR=2 python Scripts/verify_scale_targets.py --base-ref ...
```

Optional `config/scale-control/floors.yaml` overrides the floor per path
prefix: `{scopes: {"Infrastructure/helm/korenet-umbrella/charts/onekore": 1}}`.

Exit codes: `0` clean · `1` violations (all listed) · `2` usage error
(fail-closed: one of `--base-ref`/`--files`/`--all` is required).

## Exclusions

Paths under `archive`, `_acr-ctx`, `kapi-ctx*`, `.wt-pr2`, `.tmp`, `.git`,
`node_modules`, `bin`, `obj`, `dist`, `out`, `artifacts`, `generated`,
`*_zips`, `.github`, `Scripts`, and generated `rendered*.yaml` outputs are
never scanned (their sources are checked directly).

## Notes for operators

* `replicaCount: 1` on a *new* workload is allowed; the floor gate engages on
  **reductions** and on `minReplicas`. Several committed charts carry
  `autoscaling.minReplicas: 1` — editing those files will trip
  `scale.min-replicas-floor` at floor 2 until remediated or until the owner
  lowers the floor (`--replica-floor` / `KORENET_REPLICA_FLOOR` /
  `floors.yaml`). This is intentional: the gate forces the question, it does
  not guess.
* `workflow_dispatch` runs diff against `HEAD~1`.
