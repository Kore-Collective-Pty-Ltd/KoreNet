# Morgan Stanley MSNYUS33 - RM / BO / Welcome Operator Guide



Generated: 2026-05-21T19:31:45.405377+00:00

Correlation: `SOV-MS-ONBOARD-20260521`



## Re-run



```powershell

cd c:\Code\KoreNetFinal\KoreNet

python Scripts/request_morgan_stanley_rm_bo_welcome.py --correlation-id SOV-MS-ONBOARD-20260521

```



Dry-run welcome (no Graph send):



```powershell

python Scripts/request_morgan_stanley_rm_bo_welcome.py --correlation-id SOV-MS-ONBOARD-20260521 --dry-run-email

```



Live Graph send:



```powershell

$env:AZURE_TENANT_ID = "<tenant>"

$env:AZURE_CLIENT_ID = "<app-id>"

$env:AZURE_CLIENT_SECRET = "<from-key-vault>"

$env:KORENET_WELCOME_RECIPIENT = "operator@example.com"

$env:KORENET_GRAPH_SENDER_UPN = "onboarding@korenet.cloud"

python Scripts/request_morgan_stanley_rm_bo_welcome.py --correlation-id SOV-MS-ONBOARD-20260521 --send-email

```



## Microsoft Graph (`msgraph`)



| Variable | Purpose |

|----------|---------|

| `AZURE_TENANT_ID` | Entra tenant |

| `AZURE_CLIENT_ID` | App registration (Mail.Send application permission) |

| `AZURE_CLIENT_SECRET` | Client secret (store in Key Vault; inject at runtime) |

| `KORENET_GRAPH_SENDER_UPN` | Mailbox UPN used for `/users/{upn}/sendMail` |

| `KORENET_WELCOME_RECIPIENT` | Primary welcome pack recipient |



## KoreNet API auth



| Variable | Purpose |

|----------|---------|

| `KORENET_API_BASE` | Default `https://api.korenet.cloud` |

| `KORE_LICK_HMAC_KEY` | LICK signing (or auto-fetch via `fetch_lick_key_from_azure_kv.py`) |

| `KORENET_JWT_TOKEN` | Optional bearer if JWT generator unavailable |



## Key Vault secret names (references only - no values)



| Secret reference | Use |

|------------------|-----|

| `<KV:SOVEREIGN-SOV-MSNYUS33-9401238847-API-KEY-ID>` | API key identifier |

| `<KV:SOVEREIGN-SOV-MSNYUS33-9401238847-API-SECRET>` | API secret |

| `<KV:SOVEREIGN-SOV-MSNYUS33-9401238847-CLIENT-ID>` | OAuth client id |

| `<KV:SOVEREIGN-SOV-MSNYUS33-9401238847-CLIENT-SECRET>` | OAuth client secret |

| `<KV:MSNYUS33-PORTAL-LOGIN-SOV-MSNYUS33-9401238847>` | Portal login credential bundle |

| `<KV:MSNYUS33-TREASURY-API-SOV-MSNYUS33-9401238847>` | Treasury integration API |



## Portal



- https://morganstanley.bank.korenet.cloud



## Officers (configured)



- RM: Alexandra Sterling - `RM-MSNYUS33-001`

- BO: Abbas Baqueri - `BANK-OFFICER-MS-001`

## Emergency Payroll No-Reply Repair (2026-06-01)

Use this path when Ops cannot reply in Teams but execution must proceed under doctrine.

### Source envelope (authoritative)

- `deployments/sovereign_evidence/emergency_payroll_multibank_live/RB-MULTIBANK-20260601074951/runbook_plan.json`
- `deployments/sovereign_evidence/emergency_payroll_multibank_live/RB-MULTIBANK-20260601074951/OPS_NO_REPLY_EXECUTION_DIRECTIVE.txt`
- `deployments/sovereign_evidence/emergency_payroll_multibank_live/RB-MULTIBANK-20260601074951/EXECUTION_STATUS_TEMPLATE.json`

### Valid runbooks from envelope

- Morgan lane: `RB-EMERGENCY-PAYROLL-MORGAN_US_CA-20260601074951`
- ZA Standard lane: `RB-EMERGENCY-PAYROLL-ZA_STANDARD-20260601074951`

### Required confirmation phrases (exact)

- `CONFIRM RUNBOOK EXECUTION: RB-EMERGENCY-PAYROLL-MORGAN_US_CA-20260601074951`
- `CONFIRM RUNBOOK EXECUTION: RB-EMERGENCY-PAYROLL-ZA_STANDARD-20260601074951`

### No-reply execution directive (paste into Ops channel)

```text
NO REPLY REQUIRED — EXECUTION DIRECTIVE

Execute emergency payroll lane(s) via runbook executor using exact phrase matching.
If successful, drop execution evidence artifacts under:
deployments/sovereign_evidence/emergency_payroll_multibank_live/RB-MULTIBANK-20260601074951/

Required artifacts:
1) execution manifest (status + UTC timestamp)
2) correlationId
3) settlement/reconciliation proof
4) exception payloads (if any)

If no artifact appears within 10 minutes, escalate to on-call commander and Sentinel bridge.
```

### Fail-closed checks before live-fire

1. Confirmation phrase must match runbook ID exactly.
2. PNR preflight must be armed (`state=Armed`, `killSwitchArmed=false`).
3. If preflight fails/unreachable, execution must be rejected and escalated.



