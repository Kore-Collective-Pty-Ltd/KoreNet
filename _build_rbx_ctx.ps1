$ErrorActionPreference = "Stop"
$src = "C:\Code\korenetnew"
$ctx = "C:\Code\_rbx_ctx"
if (Test-Path $ctx) { Remove-Item $ctx -Recurse -Force }
New-Item -ItemType Directory -Path $ctx -Force | Out-Null

$files = @(
  "Tools/runbook-executor/package.json",
  "Tools/runbook-executor/package-lock.json",
  "Tools/runbook-executor/tsconfig.json",
  "Scripts/sovereign_cutover_v1_runbook.py",
  "Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py",
  "Scripts/execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py",
  "Scripts/execute_standard_bank_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py",
  "Scripts/execute_emergency_payroll_dispatch.py",
  "Scripts/execute_korenet_go_live_prod_001.py",
  "Scripts/execute_ingress_wave_runbook.py",
  "Scripts/rb_corridor_rescore_001.py",
  "execute_global_vault_sync_and_pairing_release.py",
  "deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json",
  "deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json",
  "deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_plan.json",
  "deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/runbook_registration_request.json",
  "deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_plan.json",
  "deployments/sovereign_evidence/korenet_go_live_prod_001/runbook_registration_request.json",
  "korenet_infrastructure/__init__.py",
  "korenet_infrastructure/sovereign/__init__.py",
  "korenet_infrastructure/sovereign/standard_bank_h2h_orchestrator.py",
  "korenet_infrastructure/sovereign/fourone7_standard_bank_h2h_dispatch.py",
  "korenet_infrastructure/sovereign/fourone7_live_swift_dispatch.py",
  "korenet_infrastructure/sovereign/_evidence.py",
  "execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py",
  "kore_lick_key_shim.py",
  "generate_superadmin_jwt_token.py"
)

$missing = @()
foreach ($f in $files) {
  $s = Join-Path $src $f
  $d = Join-Path $ctx $f
  if (Test-Path $s) {
    New-Item -ItemType Directory -Path (Split-Path $d) -Force | Out-Null
    Copy-Item $s $d -Force
  } else {
    $missing += $f
  }
}

# whole src/ dir
Copy-Item (Join-Path $src "Tools/runbook-executor/src") (Join-Path $ctx "Tools/runbook-executor/src") -Recurse -Force
# Dockerfile at ctx root
Copy-Item (Join-Path $src "Tools/runbook-executor/Dockerfile") (Join-Path $ctx "Dockerfile") -Force

Write-Host "=== missing (must be empty) ==="
if ($missing) { $missing } else { "none" }
$mb = [math]::Round((Get-ChildItem $ctx -Recurse -File | Measure-Object Length -Sum).Sum / 1MB, 2)
Write-Host "ctx size=$mb MB  files=$((Get-ChildItem $ctx -Recurse -File).Count)"
