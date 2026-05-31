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

