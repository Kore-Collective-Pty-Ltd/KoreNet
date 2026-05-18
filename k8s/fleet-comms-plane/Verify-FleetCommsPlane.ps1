# Fleet communications plane verification (Copilot/Teams/API/EventBus).
# Requires: kubectl (akskoreneet), curl, optional az for Service Bus peek.
param(
    [string]$ApiBase = "https://api.korenet.cloud",
    [string]$TeamsBotBase = "https://teams-bot.korenet.cloud",
    [string]$GovernanceProbeKey = "sovereign-fleet-readiness"
)

$ErrorActionPreference = "Continue"
$results = [System.Collections.Generic.List[object]]::new()

function Add-Result($name, $ok, $detail) {
    $results.Add([pscustomobject]@{ check = $name; ok = $ok; detail = $detail })
    $color = if ($ok) { "Green" } else { "Red" }
    Write-Host ("  [{0}] {1} - {2}" -f $(if ($ok) { "PASS" } else { "FAIL" }), $name, $detail) -ForegroundColor $color
}

Write-Host "`n=== Fleet Comms Plane Verification ===" -ForegroundColor Cyan

# AKS workloads
foreach ($dep in @(
    @{ ns = "default"; name = "korenet-api" },
    @{ ns = "korenet"; name = "korenet-akskoreneet-korenet-msteams" },
    @{ ns = "default"; name = "teams-static-tabs" }
)) {
    $ready = kubectl get deploy $dep.name -n $dep.ns -o jsonpath='{.status.readyReplicas}' 2>$null
    $want = kubectl get deploy $dep.name -n $dep.ns -o jsonpath='{.spec.replicas}' 2>$null
    Add-Result "deploy/$($dep.ns)/$($dep.name)" ($ready -eq $want -and $ready -ge 1) "ready=$ready want=$want"
}

# API health + Teams embed allowlist tabs
try {
    $h = Invoke-WebRequest -Uri "$ApiBase/health" -UseBasicParsing -TimeoutSec 30
    Add-Result "api/health" ($h.StatusCode -eq 200) "HTTP $($h.StatusCode)"
} catch { Add-Result "api/health" $false $_.Exception.Message }

$allowedTabs = @(
    "/eventbus-dashboard.html",
    "/agent-config.html",
    "/cards-dashboard.html",
    "/overdrafts-dashboard.html"
)
foreach ($path in $allowedTabs) {
    try {
        $r = Invoke-WebRequest -Uri "$ApiBase$path" -Method GET -UseBasicParsing -TimeoutSec 30
        Add-Result "api$path" ($r.StatusCode -eq 200) "HTTP $($r.StatusCode)"
    } catch { Add-Result "api$path" $false $_.Exception.Message }
}

try {
    $eb = Invoke-WebRequest -Uri "$ApiBase/eventbus-dashboard.html" -UseBasicParsing -TimeoutSec 30
    $hasHealthProbe = $eb.Content -match "fetch\s*\(\s*['\`"]/health['\`"]\s*\)"
    Add-Result "api/eventbus-dashboard health script" $hasHealthProbe $(if ($hasHealthProbe) { "present" } else { "missing (ConfigMap not synced from wwwroot)" })
} catch {
    Add-Result "api/eventbus-dashboard health script" $false $_.Exception.Message
}

# Non-allowlisted dashboard (200 when zero-trust off; 403 when on and not in allowlist)
try {
    $r = Invoke-WebRequest -Uri "$ApiBase/payments-dashboard.html" -Method GET -UseBasicParsing -TimeoutSec 30
    $zt = kubectl get deploy korenet-api -n default -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="ZeroTrust__Enabled")].value}' 2>$null
    if ([string]::IsNullOrWhiteSpace($zt)) { $zt = "unknown" }
    $ztOff = ($zt -eq "false")
    $pass = if ($ztOff) { $r.StatusCode -eq 200 } else { $r.StatusCode -eq 403 }
    Add-Result "api/payments-dashboard (zt=$zt)" $pass "HTTP $($r.StatusCode)"
} catch {
    $code = $_.Exception.Response.StatusCode.value__
    Add-Result "api/payments-dashboard" ($code -eq 403) "HTTP $code"
}

# Teams bot
try {
    $r = Invoke-WebRequest -Uri "$TeamsBotBase/api/messages" -Method POST -UseBasicParsing -TimeoutSec 30 -ContentType "application/json" -Body '{}'
    Add-Result "teams-bot POST /api/messages" ($r.StatusCode -eq 401 -or $r.StatusCode -eq 400) "HTTP $($r.StatusCode) (expect 401 without auth)"
} catch {
    $code = $_.Exception.Response.StatusCode.value__
    Add-Result "teams-bot POST /api/messages" ($code -eq 401 -or $code -eq 400) "HTTP $code"
}

# Fleet governance dry-run (in-cluster)
$corr = [guid]::NewGuid().ToString()
$dryRunJson = kubectl run fleet-dryrun-$([guid]::NewGuid().ToString('N').Substring(0,8)) `
    --rm -i --restart=Never -n default --image=curlimages/curl:8.5.0 --quiet `
    -- curl -s -w "\n%{http_code}" -X POST "http://korenet-api.default.svc.cluster.local:8080/api/v1/fleet/governance/status-check/dry-run" `
    -H "X-Governance-Probe: $GovernanceProbeKey" -H "X-Correlation-Id: $corr" -H "Content-Type: application/json" 2>&1
if ($LASTEXITCODE -eq 0 -and $dryRunJson) {
    $lines = $dryRunJson -split "`n"
    $code = $lines[-1]
    $body = ($lines[0..($lines.Length - 2)] -join "`n")
    Add-Result "fleet/governance/dry-run" ($code -eq "200") "HTTP $code; correlationId=$corr"
    if ($body -match '"totalAgents"\s*:\s*(\d+)') { Write-Host "    agents: $($Matches[1])" -ForegroundColor Gray }
} else {
    Add-Result "fleet/governance/dry-run" $false "kubectl run curl failed"
}

# Agent manifest packages (local)
$manifestRoot = Join-Path (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path "MSTeamsNotification.Module\TeamsAgentManifests"
if (Test-Path $manifestRoot) {
    $dirs = Get-ChildItem $manifestRoot -Directory | Where-Object { $_.Name -ne "production_zips" }
    $withManifest = ($dirs | Where-Object { Test-Path (Join-Path $_.FullName "manifest.json") }).Count
    Add-Result "copilot/manifest dirs" ($withManifest -ge 20) "$withManifest agent folders with manifest.json"
    $zips = @(Get-ChildItem (Join-Path $manifestRoot "production_zips") -Filter "*-copilot-manifest-v*.zip" -ErrorAction SilentlyContinue)
    Add-Result "copilot/production_zips" ($zips.Count -ge 20) "$($zips.Count) copilot ZIP packages"
} else {
    Add-Result "copilot/manifest dirs" $false "path missing: $manifestRoot"
}

# Bond secret key present
$bondKey = kubectl get secret korenet-secrets -n korenet -o jsonpath='{.data.azure-servicebus-bond-connection-string}' 2>$null
Add-Result "secret/bond-connection-string" (-not [string]::IsNullOrWhiteSpace($bondKey)) $(if ($bondKey) { "present (base64)" } else { "missing" })

Write-Host "`n=== SUMMARY ===" -ForegroundColor White
$ok = @($results | Where-Object { $_.ok }).Count
$fail = @($results | Where-Object { -not $_.ok }).Count
Write-Host "Passed: $ok  Failed: $fail  Total: $($results.Count)"
if ($fail -gt 0) { exit 1 }
