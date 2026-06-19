Set-Location "c:\Code\KoreNetFinal\KoreNet"
. .\Scripts\load_fcmo_env.ps1
$bytes = kubectl -n korenet get secret pnr-ops-auth -o jsonpath='{.data.SENTINEL_BEARER}'
$env:SENTINEL_BEARER = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($bytes))
Start-Process -FilePath kubectl -ArgumentList @("port-forward","svc/arming-control-plane","18080:8080","-n","korenetprod") -WindowStyle Hidden
Start-Sleep -Seconds 3
$corr = "SOV-FULL-RETRY-$(Get-Date -Format yyyyMMdd-HHmm)"
python Scripts/orchestrate_sovereign_full_stack_v1.py --full-golive --include-godmode --correlation-id $corr 2>&1 | Tee-Object -FilePath ".tmp-orchestration-run/sovereign-retry.log"
$env:PAYROLL_CORRIDOR_BANK_ACK = 'MT199-ACK-A2825A685F71'
$env:PAYROLL_VAULT_PAIRINGS_RESOLVED = '1'
$env:PAYROLL_RERUN_PENDING_ONLY = '1'
python Scripts/execute_payroll_quorum_live_disbursement_v1.py --correlation-id quorum-rtgs-repair-20260619 --prior-runbook EPR-RB-20260607211128-BCB3D24B --rerun-all-pending 2>&1 | Tee-Object -FilePath ".tmp-orchestration-run/payroll-retry.log"
python Scripts/launch_benjii_parallel_fleet_orchestration.py 2>&1 | Tee-Object -FilePath ".tmp-orchestration-run/benjii-retry.log"
