# RB-KRN-VAULT-FUND-001 — Human Ratification Record

Status: **PENDING OWNER RATIFICATION**

The runbook spec (`config/runbooks/rb-krn-vault-fund-001.yaml`) is fail-closed:

```yaml
disabledForExecution: true        # fail-closed until human ratification
ratifiedBy: null                  # requires human PR — never an agent
```

Per the spec, only a **human** may ratify. An agent cannot set `ratifiedBy`.
This PR exists so the owner can ratify with a single human act: **edit the two
lines below in the merge/review UI (or commit on this branch), then merge.**

```yaml
disabledForExecution: false
ratifiedBy: bryan-maiden          # human PR ratification — merge of this PR
```

## What ratification does NOT do

- The bound handler is **verification-only** — it validates the funding plan and
  returns `VERIFIED_PENDING_TREASURY_ADAPTER`. It moves NO funds.
- Execution still needs every gate in
  `config/runbooks/rb-krn-vault-fund-001.execution-checklist.yaml`:
  G1 env flag, G2 change-freeze allow-list, G3 RS256 envelope, G4 PNR preflight,
  G5 exact phrase, G6 executionIntentObject + operator-supplied allocations.
- Real vault funding needs an external treasury adapter + sovereign signer —
  neither exists in the executor today.

## Operator inputs still required at execution

- `parameters.allocations[]` — per-allocation amounts + source-of-funds evidence
- `parameters.executionIntentObject` = `{ runbookId, requestedAction:
  VERIFY_VAULT_FUNDING_PLAN, verificationOnly: true }`
- fresh RS256 approval envelope (enrolled authority)
- `CONFIRM RUNBOOK EXECUTION: RB-KRN-VAULT-FUND-001`
