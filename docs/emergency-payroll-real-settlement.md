# Emergency payroll � real settlement operator checklist

Fail-closed sovereign orchestration requires a **corridor bank channel ACK** and **live API bearer** before beneficiary dispatch. Synthetic `ACK-AUTO-*` references are rejected for production settlement.

## Required environment (`.env`)

| Variable | Source | Notes |
|----------|--------|-------|
| `PAYROLL_CORRIDOR_BANK_ACK` | Standard Bank ops / MT199 | e.g. `MT199-ACK-<bank-ref>` � not `ACK-AUTO-*` |
| `PAYROLL_CORRIDOR_BANK_ACK_BY` | Operator | e.g. `The Operator Ops` |
| `SENTINEL_BEARER` | Key Vault `korenet-secrets` | Production `https://api.korenet.cloud` rails auth |
| `LICK_HMAC_KEY` | Key Vault / Azure shim | Evidence sealing |
| `KORENET_API_BASE` | � | `https://api.korenet.cloud` |
| `PAYROLL_VAULT_BALANCE_ZAR` | Treasury | Prefund / balance gate |
| `PAYROLL_REQUIRE_PAYMENT_BANK_ACK` | � | `1` (default) |

Optional: `PAYROLL_CORRIDOR_BANK_ACK_CHANNEL=standard-bank-zar`, `KORENET_SOVEREIGN_EVIDENCE_DIR`, `CRM_API_KEY`.

**Do not** set `PAYROLL_ALLOW_SOVEREIGN_FALLBACK`, `PAYROLL_AUTO_COMPLETE`, or `PAYROLL_DRY_RUN` for a production real-money run.

## Preflight (fail fast, exit code 2)

```bash
python Scripts/execute_emergency_payroll_sovereign_orchestration.py --readiness-only
```

Readiness probes KIP/vault/CRM without CEO/CFO quorum. Full dispatch preflight also requires corridor ACK + bearer when not using `--allow-auto-complete`.

## Full production run

```bash
python Scripts/execute_emergency_payroll_sovereign_orchestration.py \
  --ceo-approval --cfo-approval
```

Expect `execution_status: READY` only when rails return real per-payment bank ACKs (not transport failures). Connection refused / unreachable API must **not** synthesize `success: true` or `ACK-AUTO-*`.

## Record corridor ACK into evidence pack

```bash
python Scripts/record_corridor_bank_channel_ack.py EPR-RB-<runbook-id> \
  --ack-reference MT199-ACK-<ref> \
  --acknowledged-by "The Operator Ops"
```

Or use `--latest-blocked` to target the newest `BLOCKED` runbook under `deployments/sovereign_evidence/emergency_payroll/`.

## Troubleshooting

| Symptom | Cause | Action |
|---------|-------|--------|
| Preflight exit 2 | Missing ACK or bearer | Fill `.env` from table above |
| `ACK-AUTO-*` in payment records | API down + fallback was enabled | Fix API; do not use sovereign fallback in prod |
| `SENT_AWAITING_ACK` | Per-payment ACK missing | Confirm rails `/api/v1/rails/rtgs` response includes `bankAck` |
| `connection refused` | API not reachable | Fix network/API; orchestrator must not mark SETTLED |
