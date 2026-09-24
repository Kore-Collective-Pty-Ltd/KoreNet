# Repair proof-of-truth, live handshake, API credentials, and unity view sync.
# Requires deployed API with DI registrations (GlobalAccountUnifiedViewOrchestrator, TenantIdentityService).
param(
    [string]$CorrelationId = "SOV-REPAIR-$(Get-Date -Format 'yyyyMMddHHmmss')",
    [switch]$Deploy,
    [string]$DeployTag = "sovereign-repair-20260519"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$env:KORENET_SOVEREIGN_STACK_OVERRIDE = "1"
$env:KORENET_QUANTUM_SOVEREIGN_OVERRIDE = "1"
$env:KORENET_MTLS_SUPERADMIN_OVERRIDE = "1"
$env:LIVE_SOVEREIGN_STACK_API = "1"

if ($Deploy) {
    & "$RepoRoot\Scripts\deploy_sovereign_global_stack.ps1" -Tag $DeployTag
}

$py = Join-Path $RepoRoot "Scripts\run_sovereign_stack_global_activations.py"
$common = @("--correlation-id", $CorrelationId, "--skip-deploy")

Write-Host "=== Phase: proof-of-truth + live handshake ==="
python $py @common --mode truth
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== Phase: unity view sync ==="
python $py @common --mode unity
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== Phase: API credentials ==="
python $py @common --mode credentials
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Repair phases complete. Evidence: deployments/sovereign_evidence/global_activations/global-$CorrelationId.json"
