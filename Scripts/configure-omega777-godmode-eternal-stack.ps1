# Operator script: validate and print Omega777 / GODMODE / Eternal stack configuration.
# Does not mutate cluster state - read-only checks + optional local orchestration dry-run.

param(
    [string]$CorrelationId = "",
    [switch]$RunOrchestration,
    [int]$Repeat = 5,
    [switch]$StrictConfig
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

if (-not $CorrelationId) {
    $CorrelationId = "OMEGA-GODMODE-ETERNAL-{0}" -f ([guid]::NewGuid().ToString("N").Substring(0, 12).ToUpper())
}

# Recommended profile from fleet registry
$env:SOVEREIGN_STACK_MODE = "ETERNAL_GODMODE"
$env:OMEGA777_ENABLED = "true"
$env:OMEGA_ULTRA_ENABLED = "true"
$env:SUPREME_SATOSHI_ENABLED = "true"
$env:ETERNAL_LIFE_ENABLED = "true"
$env:LIFE_BRIDGE_INTEGRATION_MODE = "live"
$env:LIFE_BRIDGE_URL = "https://api.korenet.cloud/api/v1/LifeBridge"
$env:KORENET_API_BASE = "https://api.korenet.cloud"
$env:PNR_PREFLIGHT_URL = "https://pnr.korenet.cloud"
$env:KORENET_GODMODE_TOGGLE = "ON"
$env:KORENET_SOVEREIGN_AUTHORITY = "ASSERTED"

if ($StrictConfig) {
    $env:SOVEREIGN_VALIDATE_CONFIG = "true"
}

Write-Host "=== Omega777 / GODMODE / Eternal stack configuration ===" -ForegroundColor Cyan
Write-Host "correlationId: $CorrelationId"

python -c @"
import json
import os
from korenet_infrastructure.services.sovereign_stack_config import (
    load_stack_registry,
    missing_required_env,
    probe_url,
    recommended_env,
)
from korenet_infrastructure.services.sovereign_stack_orchestrator import stack_health
from korenet_infrastructure.bridges.life_bridge.sovereign_stack_integration import (
    validate_sovereign_stack,
    cross_integrate_sovereign_stack,
)

reg = load_stack_registry()
print('registryVersion:', reg.get('version'))
print('stackMode:', os.environ.get('SOVEREIGN_STACK_MODE'))
print('lifeBridgeUrl:', os.environ.get('LIFE_BRIDGE_URL'))
print('omega777Probe:', probe_url('omega777'))
print('godmodeProbe:', probe_url('godmode'))
print('lifeBridgeProbe:', probe_url('lifeBridge'))
missing = missing_required_env(['all', 'omega777', 'lifeBridgeLive'])
print('missingRequiredEnv:', missing)
print('recommendedOmega777:', recommended_env('omega777'))
health = stack_health()
print('stackHealth:', json.dumps({'status': health.get('status'), 'degraded': health.get('degradedProbes')}, indent=2))
val = validate_sovereign_stack(correlation_id='$CorrelationId', fail_closed=False)
print('validate:', json.dumps({'valid': val.get('valid'), 'checks': val.get('checks')}, indent=2))
xint = cross_integrate_sovereign_stack(correlation_id='$CorrelationId')
print('crossIntegrate:', json.dumps({'synced': xint.get('targetsSynced'), 'total': xint.get('targetsTotal')}, indent=2))
"@

if ($RunOrchestration) {
    Write-Host "`n=== Running LifeBridge 5x sovereign orchestration (in-process) ===" -ForegroundColor Cyan
    $env:PNR_PREFLIGHT_DISABLED = "true"
    $env:KORENET_JWT_SECRET = if ($env:KORENET_JWT_SECRET) { $env:KORENET_JWT_SECRET } else { "dev-jwt-secret" }
    python -c @"
import json
from korenet_infrastructure.bridges.life_bridge.sovereign_stack_integration import orchestrate_sovereign_maximum
r = orchestrate_sovereign_maximum(correlation_id='$CorrelationId', repeat=$Repeat)
print(json.dumps({'correlationId': r['correlationId'], 'success': r['success'], 'cycles': len(r['cycles'])}, indent=2))
"@
}

Write-Host "`nDeploy targets:" -ForegroundColor Yellow
Write-Host "  kubectl apply -f korenet-omega777/deploy/k8s-omega777.yaml"
Write-Host "  kubectl apply -f k8s/korenet-api-configmap.yaml"
Write-Host "  helm upgrade korenet-api Infrastructure/helm/KoreNet-umbrella/charts/korenet-api"
