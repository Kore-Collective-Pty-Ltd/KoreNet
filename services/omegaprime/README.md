# OmegaPrime — Prime Continuity Kernel + Mission Registry + KUAO (Waves 001–002)

The **durable execution foundation** of the KoreNet OmegaPrime program. Two
components, one store, one deployable unit:

* **Mission Registry** (`missions.*`) — authoritative MSSQL mission records,
  the §4.3 lifecycle state machine, approval records, dependencies, evidence
  references and append-only state history.
* **Prime Continuity Kernel** (`prime.*`) — durable work queue, worker leases
  with fencing tokens, append-only checkpoints, bounded retries, dead-letters
  and a recovery sweep. This is what makes approved engineering work survive
  the end of the interactive session that dispatched it.
* **KUAO — KoreNet Universal Autonomy Orchestrator** (Wave 002) — the
  orchestration layer on top of the kernel: goal decomposition (`plan`),
  dynamic task delegation (`delegate` over the §4.2 capability registry),
  incident/human escalation (`escalate`), outcome verification
  (`verify_outcome` → `prime.MissionOutcomes`), learning feedback
  (`feedback`), and agent capability sync (`capability_sync`).

> Doctrine: fail-closed, append-only, event-emitting. The kernel executes
> **engineering** work only — it never moves money, and FINANCIAL/GOVERNANCE
> missions require recorded approvals and remain runbook/PNR gated downstream.
> The registry records approvals; it never grants authority.

## Layout

| File | Role |
|---|---|
| `models.py` | request models + lifecycle/state constants |
| `store.py` | `MssqlStore` (pyodbc) + `MemoryStore` (dev/test), one surface |
| `registry.py` | mission lifecycle, approvals, dependency/cycle rules, capability/outcome writes |
| `kernel.py` | enqueue/acquire/heartbeat/checkpoint/complete/fail/sweep |
| `capabilities.py` | KUAO §4.2 capability matching (agents + workers) |
| `kuao.py` | KUAO policy gate + goal decomposition (pure functions) |
| `worker.py` | independent worker loop + built-in + KUAO handlers |
| `events.py` | canonical KoreNet event envelope (stdout + Service Bus) |
| `app.py` | REST API |
| `db.py` | MSSQL connection wiring (env-activated) |

## Key endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | backend, durability, event-bus posture |
| POST | `/api/v1/missions` | register a mission (`PROPOSED`) |
| POST | `/api/v1/missions/{id}/transition` | lifecycle move (state machine enforced; gated moves need `approvedBy` + `approvalReference`) |
| GET | `/api/v1/missions/{id}?detail=true` | mission + history + approvals + refs + work items |
| GET | `/api/v1/status/global` | General Benjii global program status |
| GET | `/api/v1/status/{active|blocked|completed|approvals}` | filtered views |
| POST | `/api/v1/missions/{id}/dispatch` | enqueue durable work for a mission (idempotent) |
| POST | `/api/v1/kernel/acquire` | lease next work item (workers) |
| POST | `/api/v1/kernel/items/{id}/checkpoint` | append checkpoint (fencing-checked) |
| POST | `/api/v1/kernel/items/{id}/complete` / `/fail` | settle a lease |
| POST | `/api/v1/kernel/sweep` | recover expired leases |
| GET | `/api/v1/kernel/dead-letters` | triage exhausted items |
| GET/POST | `/api/v1/capabilities` | §4.2 agent capability registry (list / upsert, audited) |
| GET | `/api/v1/capabilities/match` | §4.3 delegation candidates ranked by workType/tags/autonomy ceiling |
| GET/POST | `/api/v1/missions/{id}/outcomes` | §3 learning feedback (list / record PASS-FAIL-PARTIAL) |

## Persistence

MSSQL schema: `db/azure-sql/110_omegaprime_mission_registry.sql`
(schemas `missions`, `prime`; idempotent; seeds the OMEGAPRIME program and
Waves 001–016 as durable missions) plus
`db/azure-sql/111_kuao_capability_registry.sql` (`prime.AgentCapabilities`,
`prime.MissionOutcomes`; idempotent, append-only outcomes).

Env: `OMEGAPRIME_SQL_SERVER` + `OMEGAPRIME_SQL_DATABASE` (+ optional
`OMEGAPRIME_SQL_DRIVER` / full `OMEGAPRIME_MSSQL_CONNECTION_STRING` override).
Auth is Entra-token based via `DefaultAzureCredential` — in-cluster that is
AKS Workload Identity (`azuresql-host-sa`); locally it's the `az` credential.
`OMEGAPRIME_REQUIRE_MSSQL=1` refuses to start without durable persistence —
required in production, since an in-memory queue cannot outlive the process.

## Run

```bash
# API
cd services/omegaprime
pip install -r requirements.txt
uvicorn app:app --port 8080

# worker (independent process; needs only the store)
python worker.py --lease-seconds 120 --poll-seconds 5

# tests (in-memory backend, no MSSQL needed)
pytest -q
```

## Independence test (directive §4.6)

1. Register + approve a non-financial mission; `POST …/dispatch` a `sleep`
   work item.
2. `python worker.py` acquires it, checkpoints each step.
3. `kill` the worker mid-task → run `POST /api/v1/kernel/sweep` (or start a
   second worker, which sweeps on boot) → the item is requeued, a new worker
   resumes from the last checkpoint, completes.
4. Verify: `GET /api/v1/missions/{id}?detail=true` shows the completed work
   item, checkpoint history, and audit trail.
