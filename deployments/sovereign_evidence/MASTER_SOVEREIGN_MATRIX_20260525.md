# Master Sovereign Activation Matrix

**Image tag:** `sov-full-remediation-20260525c`  
**Deployments:** `korenet-api`, `korenet-korenet-api` (AKS context `akskoreneet`, namespace `default`)  
**Generated:** 2026-05-25 (fleet activation run)

| Bank | BIC | fullSovereign | Correlation ID | Blockers |
|---|---|:---:|:---|:---|
| Morgan Stanley | MSNYUS33 | true | `SOV-MS-FULL-SOVEREIGN-20260521` | — |
| Citibank NY | CITIUS33 | true | `SOV-CITI-SCHEMA-20260521` | — |
| FNB | FIRNZAJJ | true | `SOV-FNB-FULL-20260521` | — |
| Standard Bank | SBZAZAJJ | true | `SOV-STANDARDBANK-FULL-20260521` | — |
| Nedbank | NEDSZAJJ | true | `SOV-NEDBANK-FULL-20260521` | — |
| ABSA | ABSAZAJJ | true | `SOV-ABSA-FULL-20260521` | — |
| Capitec Business | CABLZAJJ | true | `SOV-CAPITECBUSINESS-FULL-20260521` | — |
| Capitec | CABLZAJJ | true | `SOV-CAPITEC-FULL-20260521` | Retail shares BIC host |
| RMB | FIRNZAJJ | true | `SOV-RMB-FULL-20260521` | Routes via FIRNZAJJ |
| Investec | IVESZAJJ | true | `SOV-INVESTEC-FULL-20260521` | — |
| Bank of America | BOFAUS3N | true | `SOV-BANKOFAMERICA-FULL-20260521` | Edge deploy in progress (see below) |
| JPMorgan Chase | CHASUS33 | true | `SOV-JPMORGAN-FULL-20260521` | Edge deploy in progress |
| Truist | TRUSUS33 | true | `SOV-TRUIST-FULL-20260521` | Edge deploy in progress |
| BNY Mellon | IRVTUS3N | true | `SOV-BNYMELLON-FULL-20260521` | treasury_stub — confirm account before payment runbooks |
| Wells Fargo | WFBIUS6S | true | `SOV-WELLSFARGO-FULL-20260521` | treasury_stub — confirm account before payment runbooks |

**Sealed (API gates):** 15/15 banks  
**Evidence root:** `deployments/sovereign_evidence/`

## Operator hard blocks (unchanged)

- Treasury seed / payment runbooks require exact phrase: `CONFIRM RUNBOOK EXECUTION: <runbookId>`
- Morgan Stanley instruments generator still optional (phase marked blocked in report; seal is true without instruments)

## Batch re-run (full fleet)

```powershell
Set-Location C:\Code\KoreNetFinal\KoreNet
$env:KORENET_VERIFY_SSL = "0"
python Scripts/run_sov_fleet_backfill.py --correlation-id SOV-FLEET-BACKFILL-20260521
```

## Per-priority re-run (idempotent)

```powershell
# API already on 20260525c — skip deploy on MS/Citi if unchanged
python Scripts/run_morgan_stanley_full_sovereign.py --correlation-id SOV-MS-FULL-SOVEREIGN-20260521 --skip-deploy --deploy-tag sov-full-remediation-20260525c
python Scripts/apply_citibank_schema.py --correlation-id SOV-CITI-SCHEMA-20260521
python Scripts/run_citibank_full_sovereign.py --correlation-id SOV-CITI-SCHEMA-20260521 --skip-deploy
python Scripts/run_sa_banks_full_sovereign.py --correlation-date 20260521 --write-configs
python Scripts/run_us_correspondent_banks_full_sovereign.py --correlation-date 20260521 --skip-schema
```

## US edge — all the way in (no skip unless hard fail)

Edge activation runs `deploy_local_regional_edge_nodes.py` + corridor activation per bank (~15–30 min each). Timeout bumped to 1800s in apply/activate scripts.

```powershell
Set-Location C:\Code\KoreNetFinal\KoreNet
$env:KORENET_VERIFY_SSL = "0"
foreach ($bank in @("bank-of-america","jpmorgan","truist","bny-mellon","wells-fargo")) {
  python Scripts/activate_us_correspondent_corridor.py --bank $bank --correlation-id "SOV-US-CORR-EDGE-20260521-$bank"
}
```

Verify evidence: `deployments/sovereign_evidence/us_correspondent_edge_<bank>_*/activation_report.json` ? `overallOk: true`

## Deploy API (ACR + AKS)

```powershell
az acr login --name korenetsacr
powershell -NoProfile -ExecutionPolicy Bypass -File Scripts/deploy_sovereign_global_stack.ps1 -Tag sov-full-remediation-20260525c
kubectl config use-context akskoreneet
kubectl get deploy korenet-api korenet-korenet-api -n default -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.template.spec.containers[0].image}{"\n"}{end}'
```
