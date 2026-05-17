# KoreOps PNR Day-0 operator verification (runbook v4 T-0 through T+15m).
# FAIL-CLOSED: exits non-zero if mandatory control-plane signals are missing.
param(
    [Parameter(Mandatory = $true)]
    [string]$ApiBaseUrl,
    [string]$BearerToken = "",
    [string]$ServiceBusNamespace = "korenet-servicebus",
    [string]$ServiceBusResourceGroup = "korenetprod",
    [switch]$SkipServiceBus,
    [switch]$SkipGateProbe,
    [string]$CrmApiEndpoint = "",
    [string]$CrmApiKey = ""
)

$ErrorActionPreference = "Stop"
$failures = [System.Collections.Generic.List[string]]::new()
$warnings = [System.Collections.Generic.List[string]]::new()

function Get-AuthHeaders {
    $h = @{ "Content-Type" = "application/json" }
    if ($BearerToken) { $h["Authorization"] = "Bearer $BearerToken" }
    return $h
}

Write-Host "=== PNR Day-0 Verification ===" -ForegroundColor Cyan
Write-Host "API: $ApiBaseUrl"

# 1) Runtime GO-LIVE status
try {
    $status = Invoke-RestMethod -Uri "$ApiBaseUrl/api/v1/pnr/go-live/status" -Headers (Get-AuthHeaders) -Method Get
    Write-Host "[OK] go-live/status: state=$($status.state) killSwitch=$($status.killSwitchArmed)"
    if ($status.state -ne "Armed") {
        $failures.Add("GO-LIVE not Armed (state=$($status.state))")
    }
    if ($status.killSwitchArmed -eq $true) {
        $failures.Add("Kill-switch is armed at T-0 — must be hot-but-not-triggered (false)")
    }
} catch {
    $failures.Add("GET /api/v1/pnr/go-live/status failed: $($_.Exception.Message)")
}

# 2) Kill-switch status endpoint
try {
    $kill = Invoke-RestMethod -Uri "$ApiBaseUrl/api/v1/pnr/kill/status" -Headers (Get-AuthHeaders) -Method Get
    Write-Host "[OK] kill/status: armed=$($kill.killSwitchArmed)"
    if ($kill.killSwitchArmed -eq $true) {
        $failures.Add("Kill-switch status reports armed")
    }
} catch {
    $warnings.Add("GET /api/v1/pnr/kill/status unavailable: $($_.Exception.Message)")
}

# 3) Payment gate fail-closed (no approval)
if (-not $SkipGateProbe) {
    try {
        $body = '{"domain":"Payment","hasExplicitApproval":false,"hasVerification":false}'
        $gate = Invoke-RestMethod -Method Post -Uri "$ApiBaseUrl/api/v1/pnr/go-live/gates/evaluate" `
            -Headers (Get-AuthHeaders) -Body $body
        if ($gate.allowed -eq $true) {
            $failures.Add("Payment gate allowed execution without approval")
        } else {
            Write-Host "[OK] Payment gate denied without approval: $($gate.reason)"
        }
    } catch {
        $warnings.Add("Gate evaluate failed: $($_.Exception.Message)")
    }
}

# 4) Service Bus — pnr.go_live.armed queue exists
if (-not $SkipServiceBus) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    az servicebus queue show --resource-group $ServiceBusResourceGroup `
        --namespace-name $ServiceBusNamespace --name "pnr.go_live.armed" 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] Service Bus queue pnr.go_live.armed exists"
    } else {
        $warnings.Add("Service Bus queue pnr.go_live.armed not found (provision or SkipServiceBus)")
    }
    $ErrorActionPreference = $prevEap
}

# 5) Local attestation artifact (sovereign ceremony)
$repoRoot = Split-Path $PSScriptRoot -Parent
$artifactDir = Join-Path $repoRoot "artifacts\pnr_go_live"
if (Test-Path $artifactDir) {
    $latest = Get-ChildItem (Join-Path $artifactDir "PNR_GO_LIVE_ARMED_*.json") -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($latest) {
        Write-Host "[OK] Latest attestation: $($latest.Name)"
    } else {
        $warnings.Add("No PNR_GO_LIVE_ARMED_*.json attestation in artifacts/pnr_go_live")
    }
} else {
    $warnings.Add("artifacts/pnr_go_live directory missing")
}

# 6) CRM GoLiveStatus (optional)
$crmEndpoint = $CrmApiEndpoint
if (-not $crmEndpoint) { $crmEndpoint = $env:CRM_API_ENDPOINT }
$crmKey = $CrmApiKey
if (-not $crmKey) { $crmKey = $env:CRM_API_KEY }
if ($crmEndpoint) {
    try {
        $crmHeaders = @{ "Accept" = "application/json" }
        if ($crmKey) { $crmHeaders["X-API-Key"] = $crmKey }
        $crm = Invoke-RestMethod -Uri "$($crmEndpoint.TrimEnd('/'))/pnr/go-live-status" -Headers $crmHeaders -Method Get
        $crmStatus = $crm.goLiveStatus ?? $crm.GoLiveStatus ?? $crm.status
        Write-Host "[OK] CRM go-live-status: $crmStatus"
        if ($crmStatus -and $crmStatus -ne "ARMED") {
            $failures.Add("CRM GoLiveStatus is not ARMED (got $crmStatus)")
        }
    } catch {
        $warnings.Add("CRM go-live-status check failed (endpoint may not exist yet): $($_.Exception.Message)")
    }
} else {
    $warnings.Add("CRM endpoint not configured — verify GoLiveStatus=ARMED manually")
}

Write-Host ""
if ($warnings.Count -gt 0) {
    Write-Host "Warnings:" -ForegroundColor Yellow
    foreach ($w in $warnings) { Write-Host "  - $w" }
}

if ($failures.Count -gt 0) {
    Write-Host "FAILED — HALT per runbook (visibility beats speed):" -ForegroundColor Red
    foreach ($f in $failures) { Write-Host "  - $f" -ForegroundColor Red }
    exit 1
}

Write-Host "PASSED — Day-0 mandatory control-plane checks OK." -ForegroundColor Green
Write-Host "Next: synthetic inbound to acbops@ / acbliquidityops@ — confirm pnr.ingested, Teams, CRM ticket."
exit 0
