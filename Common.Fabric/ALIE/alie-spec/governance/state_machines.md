# ALIE State Machines

## Objective Lifecycle

```
                    ┌─────────┐
                    │  DRAFT  │
                    └────┬────┘
                         │ activate
                         ▼
                    ┌─────────┐
               ┌───▶│  ACTIVE │◀───┐
               │    └────┬────┘    │
               │         │         │
          resume │    suspend │  update (version++)
               │         │         │
               │         ▼         │
               │    ┌──────────┐   │
               └────┤SUSPENDED ├───┘
                    └────┬─────┘
                         │ archive
                         ▼
                    ┌──────────┐
                    │ ARCHIVED │
                    └──────────┘
```

### Objective States

| State | Description | Allowed Transitions |
|-------|-------------|-------------------|
| `DRAFT` | Initial state. Not yet active. | → `ACTIVE` (via activate) |
| `ACTIVE` | Engine is operating on this objective. | → `SUSPENDED` (via suspend), → `ARCHIVED` (via archive) |
| `SUSPENDED` | Temporarily paused. Can be resumed. | → `ACTIVE` (via resume), → `ARCHIVED` (via archive) |
| `ARCHIVED` | Terminal state. Immutable. Retained for audit. | None (terminal) |

### Objective Transition Rules

1. Only `DRAFT` → `ACTIVE` is allowed on first activation.
2. `ACTIVE` ↔ `SUSPENDED` is bidirectional.
3. `ARCHIVED` is terminal. No transitions out.
4. Updates (field changes) only allowed in `ACTIVE` or `SUSPENDED` states. Each update increments `version`.
5. Archival requires all associated executions to be in a terminal state (`FILLED`, `REJECTED`, `CANCELLED`, `FAILED`).

---

## Decision Lifecycle

```
    ┌──────────┐
    │ PROPOSED │
    └────┬─────┘
         │ pep_evaluate
         ▼
    ┌──────────────┐
    │ PEP_EVALUATED │
    └──┬────┬───┬──┘
       │    │   │
  allow│deny│   │allow_with_obligations
       │    │   │
       ▼    ▼   ▼
  ┌────────┐ ┌──────┐ ┌──────────────────────┐
  │APPROVED│ │DENIED│ │PENDING_HUMAN_APPROVAL│
  └───┬────┘ └──────┘ └──────────┬───────────┘
      │                          │
      │                     approve / reject
      │                     ┌────┴────┐
      │                     ▼         ▼
      │               ┌────────┐ ┌──────┐
      │               │APPROVED│ │DENIED│
      │               └───┬────┘ └──────┘
      │                   │
      └───────┬───────────┘
              │ execute
              ▼
         ┌──────────┐
         │ EXECUTED  │
         └──────────┘
```

### Decision States

| State | Description | Allowed Transitions |
|-------|-------------|-------------------|
| `PROPOSED` | Engine generated a decision. Awaiting PEP. | → `PEP_EVALUATED` |
| `PEP_EVALUATED` | PEP has evaluated the decision. | → `APPROVED`, → `DENIED`, → `PENDING_HUMAN_APPROVAL` |
| `APPROVED` | Decision is authorized for execution. | → `EXECUTED` |
| `DENIED` | Decision was denied by PEP or human. Terminal for this decision. | None (terminal) |
| `PENDING_HUMAN_APPROVAL` | PEP returned `allow_with_obligations` requiring human sign-off. | → `APPROVED`, → `DENIED` |
| `EXECUTED` | Decision was sent for execution. Terminal. | None (terminal) |

### Decision Transition Rules

1. All decisions start as `PROPOSED`.
2. PEP evaluation is mandatory. No direct `PROPOSED` → `APPROVED`.
3. `DENIED` is terminal. A new decision must be created to retry.
4. `PENDING_HUMAN_APPROVAL` requires action from an authorized role (see governance overrides).
5. Human approval timeout: 15 minutes. If no action, decision auto-transitions to `DENIED` with reason `approval_timeout`.

---

## Execution Lifecycle

```
    ┌────────────┐
    │ PENDING_PEP│
    └─────┬──────┘
          │ pep_attestation_received
          ▼
    ┌────────────┐
    │ AUTHORIZED │
    └─────┬──────┘
          │ submit_to_venue
          ▼
    ┌───────────┐
    │ SUBMITTED │
    └──┬──┬──┬──┘
       │  │  │
       │  │  └─────────────────────┐
       │  │                        │
       │  │ partial_fill           │ reject
       │  ▼                        ▼
       │ ┌──────────────────┐  ┌──────────┐
       │ │ PARTIALLY_FILLED │  │ REJECTED │
       │ └──────┬───────────┘  └──────────┘
       │        │
       │   fill │
       │        │
       ▼        ▼
    ┌────────┐
    │ FILLED │
    └────────┘

    (From PENDING_PEP, AUTHORIZED, SUBMITTED, PARTIALLY_FILLED)
          │ cancel
          ▼
    ┌───────────┐
    │ CANCELLED │
    └───────────┘

    (From SUBMITTED, PARTIALLY_FILLED)
          │ system_failure
          ▼
    ┌────────┐
    │ FAILED │
    └────────┘
```

### Execution States

| State | Description | Allowed Transitions |
|-------|-------------|-------------------|
| `PENDING_PEP` | Awaiting PEP attestation. | → `AUTHORIZED`, → `CANCELLED` |
| `AUTHORIZED` | PEP attestation received. Ready for venue submission. | → `SUBMITTED`, → `CANCELLED` |
| `SUBMITTED` | Order submitted to execution venue. | → `PARTIALLY_FILLED`, → `FILLED`, → `REJECTED`, → `CANCELLED`, → `FAILED` |
| `PARTIALLY_FILLED` | Partial fill received from venue. | → `FILLED`, → `CANCELLED`, → `FAILED` |
| `FILLED` | Order fully filled. Terminal. | None (terminal) |
| `REJECTED` | Venue rejected the order. Terminal. | None (terminal) |
| `CANCELLED` | Order cancelled by engine or human. Terminal. | None (terminal) |
| `FAILED` | System failure during execution. Terminal. | None (terminal) |

### Execution Transition Rules

1. All executions start as `PENDING_PEP`.
2. `PENDING_PEP` → `AUTHORIZED` requires a valid `pep_attestation_token` (not expired, max 60 seconds TTL).
3. `AUTHORIZED` → `SUBMITTED` is automatic once the venue accepts the order.
4. `SUBMITTED` → `PARTIALLY_FILLED` → `FILLED` is the happy path.
5. Terminal states: `FILLED`, `REJECTED`, `CANCELLED`, `FAILED`. No transitions out.
6. Cancellation is allowed from any non-terminal state. If partially filled, the unfilled portion is cancelled.
7. `FAILED` is set by the system on unrecoverable errors (venue timeout, network failure after retries).

### Conflict Behavior

| Scenario | Response |
|----------|----------|
| Transition to current state | Idempotent. Return 200 with current state. |
| Illegal transition (e.g., `FILLED` → `SUBMITTED`) | Return 409 Conflict with error code `ALIE-4092`. |
| Concurrent state change | Last-write-wins within legal transitions. Event stream records all transitions for audit. |

---

## Policy Lifecycle

```
    ┌──────────────────┐
    │ PENDING_APPROVAL │
    └────────┬─────────┘
             │ first_approval
             ▼
    ┌──────────────────┐
    │ FIRST_APPROVAL   │
    └────────┬─────────┘
             │ second_approval (different approver)
             ▼
    ┌──────────┐
    │ APPROVED │
    └────┬─────┘
         │ activate
         ▼
    ┌────────┐
    │ ACTIVE │
    └────┬───┘
         │ supersede (new policy activated)
         ▼
    ┌────────────┐
    │ SUPERSEDED │
    └────────────┘

    (From PENDING_APPROVAL, FIRST_APPROVAL)
         │ reject
         ▼
    ┌──────────┐
    │ REJECTED │
    └──────────┘
```

### Policy States

| State | Description | Allowed Transitions |
|-------|-------------|-------------------|
| `PENDING_APPROVAL` | New policy awaiting first approval. | → `FIRST_APPROVAL`, → `REJECTED` |
| `FIRST_APPROVAL` | First approval received. Awaiting second (dual-control). | → `APPROVED`, → `REJECTED` |
| `APPROVED` | Dual approval received. Ready for activation. | → `ACTIVE` |
| `ACTIVE` | Currently enforced policy. Only one active at a time. | → `SUPERSEDED` |
| `SUPERSEDED` | Replaced by a newer active policy. Retained for audit. | None (terminal) |
| `REJECTED` | Policy was rejected during approval. Terminal. | None (terminal) |

### Policy Transition Rules

1. Dual-control: two distinct approvers required. Same approver cannot approve twice.
2. Same-role approval is prohibited (`dual_approval_same_role_prohibited: true`).
3. Only one policy can be `ACTIVE` at any time. Activating a new policy supersedes the current one atomically.
4. `REJECTED` and `SUPERSEDED` are terminal.
