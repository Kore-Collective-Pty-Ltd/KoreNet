# Euroclear OmegaFinal Integration

## Status

Euroclear is registered in the OmegaFinal product fabric as
`BLOCKED_EVIDENCE_INTEGRITY`. The adapter is production-shaped and fail-closed,
but no external Euroclear connectivity, participant admission, custody position,
or settlement confirmation is claimed.

Generated KoreNet PDFs, screenshots, registry entries, ISINs, and custody reports
are internal artifacts. They do not prove Euroclear registration, custody, or
settlement.

## Authority

- Operator mode: `HUMAN_ONLY`
- Authentication: Entra RBAC for ordinary operator access
- Submission approval: BPM maker-checker
- Autonomous mode: enabled for health/status polling, evidence capture, anomaly
   detection, and reconciliation proposals
- AI instruction submission, approval participation, settlement execution, and
   custody-truth promotion: disabled
- External truth: Euroclear-issued reference plus independent reconciliation

## Required Deployment Configuration

All values must be supplied through Key Vault and Workload Identity-backed
deployment configuration. Never inline them in manifests or logs.

| Setting | Requirement |
|---|---|
| `EUROCLEAR_CLIENT_ID` | Euroclear-issued OAuth client ID |
| `EUROCLEAR_CLIENT_SECRET` | Key Vault reference |
| `EUROCLEAR_AUTH_URL` | Approved absolute HTTPS OAuth endpoint |
| `EUROCLEAR_API_BASE` | Approved absolute HTTPS settlement endpoint |
| `EUROCLEAR_CLIENT_CERT_PATH` | Mounted Euroclear-approved mTLS certificate |
| `EUROCLEAR_CLIENT_KEY_PATH` | Mounted private-key path |
| `KORE_LICK_HMAC_KEY` | Key Vault-backed LICK key |
| `EUROCLEAR_KILL_SWITCH` | Operational kill-switch input |

The connector refuses connection if any setting is absent, a URL is not HTTPS,
an mTLS file is unreadable, OAuth fails, or OAuth returns no access token. There
is no sovereign-authentication override.

## Submission Contract

1. A human operator creates a DvP/FoP instruction through the authenticated control plane.
2. BPM maker-checker approval authorizes submission.
3. The request carries KoreID, UETR, idempotency key, exact decimal amount,
   settlement date, accounts, and beneficiary BIC.
4. A successful HTTP response is accepted only when Euroclear returns an
   `instructionId` or `instruction_id`.
5. `SUBMITTED` is not settlement or custody evidence.
6. Confirmation capture requires a Euroclear `confirmation_reference`.
7. Finality requires independent position and cash reconciliation before any
   state is promoted to reconciled, available, or spendable.

## Evidence and Error Routing

- Registration and custody assertions must pass
  `services/shared/custody_registration_guard.py` for the exact instrument.
- Connection failures route to `korenet-infrastructure-errors`.
- Submission failures route to `korenet-settlement-errors`.
- Compliance and custody exceptions route to their mapped KoreNet topics.
- Every event includes correlation, causation, UTC timestamp, and event type.

## Readiness Gate

Production activation remains blocked until all of the following are evidenced:

1. Euroclear or sponsor-bank participant admission.
2. Approved endpoint metadata and OAuth/mTLS credentials.
3. Sandbox contract tests against the approved Euroclear environment.
4. Provider-issued instruction and confirmation references.
5. Inbound confirmation persistence and replay protection.
6. Independent securities-position and cash-leg reconciliation.
7. Failure, recovery, and kill-switch rehearsal.
8. Governed deployment runbook with immutable image and rollback evidence.

The deterministic offline harness is
`tests/test_euroclear_connector_contract.py`. It never contacts Euroclear.
