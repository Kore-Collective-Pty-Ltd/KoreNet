# Scale Control — durable human scale-down instructions

The authority layer for scaling the fleet **down**. KoreNet automation may
scale workloads **up** and replace failed capacity at any time; it may hold a
workload below its approved floor **only** while a durable, authenticated
human scale-down instruction is in force. This directory is where those
instructions live.

Consumed by `KoreNet.OmegaEngine/DesiredState/ScaleInstructionReconciler.cs`
(via `FileScaleInstructionStore`) alongside the Desired State Manifest corpus
in `config/desired-state/` — the DSM supplies the approved floor, this store
supplies the only recognised evidence of intent to go below it.

## Model

One `*.json` file per instruction in `instructions/`, each conforming to
`scale-down-instructions.schema.json`:

| Field | Meaning |
|---|---|
| `instructionId` | `sdi-<date>-<slug>`; cited by every reconcile decision it drives |
| `issuedBy.humanIdentity` | The human who issued it — agents hold no scale-down authority |
| `issuedBy.authority` | The human authority grant acted under (owner, platform-lead, incident-commander, ...) |
| `authenticatedBy` | How the issuer was authenticated (KoreID session / MFA / signed approval envelope) |
| `scope.kind` | `desk` \| `node` \| `workload` |
| `scope.namespace` | Kubernetes namespace — **required** for `workload` scope |
| `scope.selector` | Workload name (or `*` for the whole namespace), node name, or desk id |
| `requestedReplicas` | Count the human instructed — `0` (full suspend) is legal only here |
| `issuedAt` | UTC ISO-8601 instant issued |
| `reason` | Human-authored reason, echoed onto every decision |
| `expiresAt` | UTC lapse instant, or `null` (endures until explicitly restored/revoked) |
| `restorationCondition` | Human-readable restore condition — evidence only, never interpreted by the reconciler |
| `status` | `issued` \| `active` \| `expired` \| `restored` \| `revoked` |

## Lifecycle

- `issued` / `active` — enforced every reconcile until `expiresAt` lapses.
  The instruction is **durable**: it binds on every cycle, not just the first.
- `expiresAt` reached, or the file's `status` is set to `expired` /
  `restored` / `revoked` — the reconciler restores the **prior approved
  target** and the file is kept as the audit record. Never delete an
  instruction file; terminal status is how intent ends.

## Semantics — what is NOT authority

- **A pre-existing low replica count is not intent.** If a workload runs below
  its approved target with no matching instruction, the reconciler emits an
  *unexplained-reduction discrepancy* and keeps the approved target — it does
  not bless the low count.
- **Deployments, maintenance windows, cost pressure, low traffic, and agent
  decisions supply no implicit authority.** They may motivate a human to issue
  an instruction; they never constitute one.
- **Automation scales up and replaces failures; it never suspends the idle.**
- A **failed pod, capacity shortage, or unavailable external node** is an
  availability incident — recorded and answered with a governed recovery
  signal, never read as a scale-down instruction.
- A target with **unresolved desk/node membership** is a discovery issue —
  reconciled to the approved target with the flag raised, never silently
  exempted.

## Authoring an instruction

1. Confirm the human identity, authority grant, and authentication evidence —
   these are the gate, not a formality.
2. Write one file under `instructions/`, `sdi-<yyyymmdd>-<slug>.json`,
   conforming to the schema. `scope` must resolve to real targets or the
   instruction binds nothing.
3. Validate: `python -m json.tool instructions/<file>.json` (schema
   validation per `scale-down-instructions.schema.json`).
4. To end an instruction early, set `status` to `restored` (or `revoked`).
   To let it lapse, rely on `expiresAt` — or set `status: expired`.

## Files

| Path | Contents |
|---|---|
| `scale-down-instructions.schema.json` | JSON Schema 2020-12 contract |
| `instructions/` | One instruction per `*.json` file (currently empty — no scale-down in force) |
