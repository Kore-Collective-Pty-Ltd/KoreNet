# Assembles a compact ACR build context containing only the paths the
# runbook-executor Dockerfile COPYs, then prints the context path.
# Building from the full repo root times out (huge context); this fixes that.
param(
  [string]$Src = "c:\Code\KoreNetFinal\KoreNet",
  [string]$Ctx = "c:\Code\KoreNetFinal\_rbx_ctx"
)
$ErrorActionPreference = "Stop"
if (Test-Path $Ctx) { Remove-Item $Ctx -Recurse -Force }
New-Item -ItemType Directory -Path $Ctx | Out-Null

# Directory trees (exclude build artifacts / python caches)
robocopy "$Src\Tools\runbook-executor" "$Ctx\Tools\runbook-executor" /E /XD node_modules dist /NFL /NDL /NJH /NJS /NP | Out-Null
robocopy "$Src\Scripts" "$Ctx\Scripts" /E /XD __pycache__ /NFL /NDL /NJH /NJS /NP | Out-Null
robocopy "$Src\korenet_infrastructure" "$Ctx\korenet_infrastructure" /E /XD __pycache__ /NFL /NDL /NJH /NJS /NP | Out-Null
robocopy "$Src\config\vaults" "$Ctx\config\vaults" /E /NFL /NDL /NJH /NJS /NP | Out-Null

# Individual files referenced by COPY
$files = @(
  "Scripts\requirements-orchestration.txt",
  "Scripts\sovereign_cutover_v1_runbook.py",
  "Scripts\execute_fnb_enloprox_local_book_transfer_29_9m.py",
  "Scripts\execute_fnb_4one7movement_local_book_transfer_5100.py",
  "Scripts\execute_fnb_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py",
  "Scripts\execute_standard_bank_operational_treasury_h2h_intracompany_liquidity_22m_20260603.py",
  "Scripts\execute_emergency_payroll_dispatch.py",
  "Scripts\execute_payroll_statutory_remittance_sars_labour_v1.py",
  "Scripts\execute_payroll_quorum_live_disbursement_v1.py",
  "Scripts\load_pnr_env_from_koreconfigsa.py",
  "Scripts\pnr_preflight_check.py",
  "Scripts\execute_korenet_go_live_prod_001.py",
  "Scripts\execute_customer_visible_full_stack_go_live_v1.py",
  "Scripts\probe_life_ladder_phase0.py",
  "Scripts\execute_ingress_wave_runbook.py",
  "execute_global_vault_sync_and_pairing_release.py",
  "execute_fnb_treasury_observability_onboarding.py",
  "korenet_infrastructure\__init__.py",
  "korenet_infrastructure\services\__init__.py",
  "korenet_infrastructure\services\sovereign_stack_orchestrator.py",
  "config\runbooks\rb-customer-visible-full-stack-go-live-v1.yaml",
  "korenet_portal\visibility_settlements.json",
  "execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py",
  "generate_fnb_dossantos_300k_zar_ledger_deposit_pack.py",
  "kore_lick_key_shim.py",
  "generate_superadmin_jwt_token.py"
)
$missing = @()
foreach ($f in $files) {
  $sp = Join-Path $Src $f
  if (-not (Test-Path $sp)) { $missing += $f; continue }
  $dp = Join-Path $Ctx $f
  $dd = Split-Path $dp -Parent
  if (-not (Test-Path $dd)) { New-Item -ItemType Directory -Path $dd -Force | Out-Null }
  Copy-Item $sp $dp -Force
}
if ($missing.Count -gt 0) {
  Write-Host "MISSING SOURCE FILES:`n$($missing -join "`n")"
  throw "Compact context missing $($missing.Count) source file(s)."
}
$sizeMB = [math]::Round((Get-ChildItem $Ctx -Recurse -File | Measure-Object Length -Sum).Sum / 1MB, 1)
$count = (Get-ChildItem $Ctx -Recurse -File).Count
Write-Host "CONTEXT READY: $Ctx  files=$count  sizeMB=$sizeMB"
