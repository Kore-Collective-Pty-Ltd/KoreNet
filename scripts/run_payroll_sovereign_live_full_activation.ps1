# Emergency payroll + full sovereign stack: approve, acknowledge, live cards/pairings.
param(
    [string]$PriorRunbook = "EPR-RB-20260520130840-2124F30D",
    [string]$CorrelationId = "SOV-PAYROLL-LIVE-$(Get-Date -Format 'yyyyMMddHHmmss')",
    [switch]$SkipGlobalActivations,
    [switch]$SkipPayrollRerun,
    [switch]$SkipDeploy
)

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
Set-Location $Repo

# CRM + sovereign override
$env:KORENET_SERVICE_SECRET = if ($env:KORENET_SERVICE_SECRET) { $env:KORENET_SERVICE_SECRET } else { 'NotMyCircu$_NotMyMonkey$' }
$env:PAYROLL_CRM_API_KEY = $env:KORENET_SERVICE_SECRET
$env:PAYROLL_ROSTER_SOURCE = 'crm'
$env:CRM_PAYROLL_API_BASE = 'https://crm.korenet.cloud'
$env:KORENET_API_BASE = if ($env:KORENET_API_BASE) { $env:KORENET_API_BASE } else { 'https://api.korenet.cloud' }

# Full sovereign stack live
$env:KORENET_SOVEREIGN_STACK_OVERRIDE = '1'
$env:KORENET_QUANTUM_SOVEREIGN_OVERRIDE = '1'
$env:KORENET_MTLS_SUPERADMIN_OVERRIDE = '1'
$env:PAYROLL_SOVEREIGN_OVERRIDE_ACKS = '1'
$env:FOURONE7_ALLOW_SOVEREIGN_AUTO_ACK = '1'
$env:LIVE_SOVEREIGN_STACK_API = '1'
$env:PAYROLL_LIVE_BANK_DOCS = '1'
$env:PAYROLL_LIVE_BANK_DOCS_WORKERS = '6'
$env:PAYROLL_PAYPACK_WORKERS = '12'
$env:KIP_SKIP_LIVE_HANDSHAKE = '0'
$env:PAYROLL_AUTO_COMPLETE = '1'
$env:PAYROLL_OPERATOR_HANDOVER_REQUIRED = '0'
$env:PAYROLL_REQUIRE_CRM = '1'
$env:PAYROLL_VAULT_BALANCE_ZAR = if ($env:PAYROLL_VAULT_BALANCE_ZAR) { $env:PAYROLL_VAULT_BALANCE_ZAR } else { '100000000' }
$env:KORENET_SOVEREIGN_EVIDENCE_DIR = Join-Path $Repo 'deployments\sovereign_evidence'
$env:AZURE_IDENTITY_DISABLE_CP = '1'

Write-Host "=== Phase 1: Global sovereign stack (approvals, acks, cards, pairings) ===" -ForegroundColor Cyan
if (-not $SkipGlobalActivations) {
    $globalArgs = @(
        'Scripts/run_sovereign_stack_global_activations.py',
        '--mode', 'all',
        '--correlation-id', $CorrelationId
    )
    if ($SkipDeploy) { $globalArgs += '--skip-deploy' }
    python @globalArgs
    if ($LASTEXITCODE -ne 0) { Write-Warning "Global activations returned exit $LASTEXITCODE" }
}

Write-Host "=== Phase 2: Payroll rerun (new + changed + Portes) with sovereign override ===" -ForegroundColor Cyan
if (-not $SkipPayrollRerun) {
    python Scripts/execute_emergency_payroll_sovereign_orchestration.py `
        --sovereign-override `
        --rerun-pending `
        --rerun-changed `
        --rerun-new `
        --prior-runbook $PriorRunbook `
        --include-name portes `
        --include-beneficiary EMP-279075 `
        --ceo-approval `
        --cfo-approval `
        --payroll-funds-zar 100000000 `
        --output-json (Join-Path $Repo 'artifacts\emergency_payroll\last-run.json')
    if ($LASTEXITCODE -ne 0) { throw "Payroll orchestration failed with exit $LASTEXITCODE" }
}

$lastRun = Get-Content (Join-Path $Repo 'artifacts\emergency_payroll\last-run.json') -Raw | ConvertFrom-Json
$runbookId = $lastRun.'6_runbook_id'
Write-Host "Latest runbook: $runbookId" -ForegroundColor Green

Write-Host "=== Phase 3: KoreOne cards + welcome letters (all CRM) ===" -ForegroundColor Cyan
python Scripts/generate_emergency_payroll_welcome_letters.py --runbook-id $runbookId

Write-Host "=== Phase 4: Refresh PayPacks (live bank docs) on latest runbook ===" -ForegroundColor Cyan
python Scripts/backfill_emergency_payroll_paypacks.py `
    --runbook-dir (Join-Path $Repo "deployments\sovereign_evidence\emergency_payroll\$runbookId") `
    --scope refresh `
    --force-name portes `
    --force-id EMP-279075

Write-Host "=== Complete ===" -ForegroundColor Green
Write-Host "Runbook: $runbookId"
Write-Host "Evidence: deployments\sovereign_evidence\emergency_payroll\$runbookId"
