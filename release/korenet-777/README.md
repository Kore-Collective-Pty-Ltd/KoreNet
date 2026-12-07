# KoreNet 7.7.7 multi-site production install

`manifest.json` is the sealed `KORENET_777_MULTI_SITE_FULL_PRODUCTION_INSTALL_GO_LIVE`
manifest (CRM, KCM1, KCM2, CARD, NCD). `artifacts/` holds the Treasury and Payroll
workflow definitions it references. The engine is
[`korenet_infrastructure/release777`](../../korenet_infrastructure/release777).

The engine never deploys, enables traffic, moves money or publishes the go-live
receipt. Every gated stage and gated workflow transition is returned as a proposal
to be executed through `runbooks_execute` with `CONFIRM RUNBOOK EXECUTION: <runbookId>`
and a passing PNR preflight. The `RB-K777-*` runbooks are registered in the
runbook-executor; see [Executor runbooks](#executor-runbooks).

## Commands

```powershell
python -m korenet_infrastructure.release777 validate
python -m korenet_infrastructure.release777 status  --store <dir> [--require-go] [--publish]
python -m korenet_infrastructure.release777 ingest  --store <dir> --request receipt-request.json
python -m korenet_infrastructure.release777 revoke  --store <dir> --receipt-id <id> --reason "<why>"
python -m korenet_infrastructure.release777 probe   --store <dir> --site NCD --path /ready [--record]
python -m korenet_infrastructure.release777 advance --workflow treasury --from MAPPED --to RESERVED --evidence ev.json
python -m korenet_infrastructure.release777 finality --route ISO20022 --evidence ev.json
```

`--publish` sends controller events through the EventBus singleton; without it events
are logged and reported as `LOG_ONLY` (not delivered).

## Manifest digest

`manifestDigest` = SHA-256 of the manifest without `manifestDigest`, serialised as
sorted-key compact JSON. Any edit must be re-sealed; `deploymentExecuted` and
`productionVerified` must stay `false` (completion is computed, never declared).

## Receipt request

```json
{
  "kind": "drift-reports",
  "scope": "NCD",
  "stage": "READBACK_EACH_SITE",
  "status": "PASS",
  "idempotencyKey": "ci-4711-ncd-drift",
  "source": "azure-devops",
  "evidence": {"sourceRuntimeDrift": 0, "runtimeDigest": "sha256:<64 hex>"}
}
```

- `kind`: a `requiredReceipts` entry, or `external-evidence` (scope `BUNDLE`,
  `evidence.item` exactly matching a `pendingLiveEvidence` entry).
- `scope`: a site, `SHARED`, `TREASURY`, `PAYROLL` or `BUNDLE`.
- `status`: `PASS` or `FAIL`. Revocation is done with `revoke`.
- Receipts are append-only; a new receipt for the same chain must extend the current
  head (the CLI fills `predecessorReceiptId`). Card data (PAN/CVV/PIN/track/chip),
  private keys and seed phrases are rejected at ingress.

Evidence is re-validated, not trusted, for these kinds:

| Kind | Required evidence |
|---|---|
| `runtime-health` | `ready: true` |
| `drift-reports` | `sourceRuntimeDrift: 0` (integer), `runtimeDigest` |
| `artifact-digests` | `artifactDigest` (must equal the site's `runtimeDigest`) |
| `treasury-zero-double-count-check` | `positions[]` - mirror rule is recomputed |
| `treasury-workflow-readback` | `artifactId: KORENET-TREASURY-777-WORKFLOW` |
| `payroll-readiness-readback` | `controls` with every KCM1 control `true` |
| `cross-system-sync` | `sites[]` covering every target |

Monetary values are `DECIMAL_STRING`s; floats are rejected. A store is bound to one
manifest digest; a resealed manifest needs a new store. `probe --path` must be the
site's readiness path; redirects are not followed. Readback evidence older
than `--max-age-hours` (default 24) holds the decision.

## Approval bands (`approval-policy.json`)

Owner policy, 2026-11-29. Applied to every gated proposal, on the instruction total
in the instruction's currency. Every band still needs the confirmation phrase, PNR
preflight and approval envelope.

| Amount | Tier | Additional approval |
|---|---|---|
| ≤ 5,000,000.00 | `STANDARD` | none |
| > 5,000,000.00 | `APPROVER` | one named human approver |
| > 500,000,000.00 | `OWNER` | a human checker, and the owner must be the maker or the checker |
| > 5,000,000,000.00 | `QUORUM` | two distinct human approvers, one of them the owner |

A missing or malformed amount is evaluated at `QUORUM`. Automated authorities never
count as approvers. Install-stage runbooks move no money and need no named approver.
`python -m korenet_infrastructure.release777 approval --amount <x> [--approvals file]`
shows the requirement and checks supplied approvals.

### Checkers

Buddy Ford, Millicent Bozeman, Zaheer Sheikh and Guy Vandal are enrolled as
**checker-only** human authorities (owner directive 2026-12-07). Their approvals
count only as the second signature of a maker/checker pair: never as the maker,
and never as the sole approver of any runbook.

- Each checker has a non-exportable key, `kv-korenet-approvers/rb-checker-<authority-id>`,
  that only their own account can sign with.
- To approve, the checker runs this while signed in as themselves:

  ```
  python Scripts/sign_checker_approval.py --authority-id <id> --runbook-id <id> \
      --correlation-id <uuid> --parameters-file instruction.json --out checker.json
  ```

- The envelope lives at most 290 seconds, so the operator must submit it with the
  maker envelope straight away.

## Executor runbooks

The 16 `RB-K777-*` runbooks are executable in the runbook-executor
([`k777Runbooks.ts`](../../Tools/runbook-executor/src/k777Runbooks.ts)). Each runs only
after the executor's approval, change-freeze, PNR, confirmation-phrase and
execution-intent gates. Money runbooks are additionally banded in the approval gate
([`k777ApprovalBands.ts`](../../Tools/runbook-executor/src/k777ApprovalBands.ts)): the band
is checked against the declared approvers before any envelope nonce is consumed. The
publication runbook needs an envelope signed by the owner. Every outcome other than
`COMPLETED` is published to the runbook's error topic as `K777_RUNBOOK_NOT_COMPLETED`
and recorded `UNKNOWN` with no automatic retry.

| Runbook | Handler behaviour |
|---|---|
| `LIVE-AZURE-MAPPING-VALIDATION-AFTER-APPROVAL` | Read-only: checks every mapped workload/Service and the executor's RBAC. |
| `DEPLOY-*` (sites: CRM, KCM1, CARD, KCM2) | Blue/green: deploys the digest-pinned image to the slot the Service does not select (`<workload>` or `<workload>-k777`) with a `<service>-k777-candidate` Service; rollout, digest and readiness gates with automatic rollback. Receives no traffic. |
| `DEPLOY-FOUNDATION-SHARED-CONTRACTS` / `DEPLOY-TREASURY-WORKFLOW` / `DEPLOY-PAYROLL-WORKFLOW` | Workflow binding (needs `tenantId`): checks the manifest digest, and for TREASURY/PAYROLL that the workflow artifact is declared by the manifest with matching unit and owners. Then probes every owner site through its live Service and confirms the governed reservation API answers an authenticated read with `404 RESERVATION_NOT_FOUND`. Stores the activation record as a run artifact. Creates no workload. |
| `DEPLOY-NCD` | Stateful release adoption (needs `tenantId`, `image` as `ncd-portal:<40-hex commit>`, `rolloutCorrelationId`). Adopts a `COMPLETED`, non-dry-run run of `RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001`, which updates in place with volumes attached, verifies health and readiness, and rolls back automatically. Re-verifies the live template, every owned pod on the settled revision, and `/ready`. Read-only. |
| `ENABLE-ONLY-VERIFIED-TRAFFIC` | Switches each `CONDITIONAL_GO` site's Service to its ready candidate, recording the previous selector; restores it if the live probe fails. Sites sharing a Service switch together. NCD serves in place once its governed rollout is verified, so it is re-verified and recorded with no selector switch. |
| `ROLLBACK` | Restores the recorded selector, or removes a non-serving candidate. NCD is refused here: it rolls back through `RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001` with its verified `rollbackImage`. |
| `PUBLISH-MULTI-SITE-GO-LIVE-RECEIPT` | Recomputes the manifest digest, requires `GO` everywhere, stores the canonical receipt as a run artifact. |
| `TREASURY-RESERVE` / `PAYROLL-RESERVE` | Prepares a two-phase reservation (`/api/v1/treasury/reservations/prepare`) with the exact decimal amount. Sends nothing. |
| `TREASURY-INSTRUCT` / `PAYROLL-RELEASE` | Verifies the `RESERVED` hold and the selected rail runbook's `COMPLETED` run record, then commits and registers the already-dispatched instruction. A failed rail releases the hold; an unknown one goes to `RECONCILING`. Settlement stays `PENDING`. |

Deploy targets come from [`deploy-targets.json`](deploy-targets.json) (read-only discovery).

SHARED, TREASURY and PAYROLL are bound to their owner sites rather than run as standalone workloads. The manifest's architecture principle forbids duplicate sources of truth, and the workflow artifacts name the owners:

| Unit | Owners |
|---|---|
| SHARED | all sites |
| TREASURY | CRM, KCM2 |
| PAYROLL | KCM1, KCM2, NCD |

NCD is a StatefulSet with one data volume per pod, so it is never forked into a blue/green copy; it is released by its own governed rollout runbook and adopted by `RB-K777-DEPLOY-NCD`. Its readiness probe (`/ready`) is also used for owner health checks.

CARD/KCM2 share the `cardportal` Service and use `/health/live`, confirmed on 2026-12-06.

Before live use:

- Run the executor bootstrap rollout (`runbook-executor-bootstrap-rollout.yml`) with an image built from main. It applies [`rbac-k777-release-rollout.yaml`](../../deploy/k8s/mcp-runbook-executor/rbac-k777-release-rollout.yaml) and verifies it.
- `bryan-maiden` must carry `automated: false` in the live trusted authority registry (`korenet-trusted-authorities` secret; source of record [`trusted-authorities.json`](../../docs/runbooks/registration/signer/trusted-authorities.json)). Bands above 5,000,000.00 and the publication runbook fail closed until then. The executor reads the registry at pod start.

Set `RUNBOOK_DISABLE_K777` (or the per-runbook flag) to disable these runbooks.
