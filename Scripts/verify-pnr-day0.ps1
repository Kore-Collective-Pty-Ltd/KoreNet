# KoreOps PNR Day-0 operator verification (runbook v4 T-0 through T+15m).
# FAIL-CLOSED: exits non-zero if mandatory control-plane signals are missing.
param(
    [Parameter(Mandatory = $true)]
    [string]$ApiBaseUrl,
    [string]$BearerToken = "",
    [string]$ApiKey = "",
    [string]$ServiceBusNamespace = "korenet-servicebus-premium",
    [string]$ServiceBusResourceGroup = "korenetprod",
    [switch]$SkipServiceBus,
    [switch]$SkipGateProbe,
    [string]$CrmApiEndpoint = "",
    [string]$CrmApiKey = ""
)

$ErrorActionPreference = "Stop"
$failures = [System.Collections.Generic.List[string]]::new()
$warnings = [System.Collections.Generic.List[string]]::new()
$base = $ApiBaseUrl.TrimEnd('/')

function Get-AuthHeaders {
    $h = @{ "Content-Type" = "application/json"; "Accept" = "application/json" }
    if ($BearerToken) {
        $h["Authorization"] = "Bearer $BearerToken"
    } elseif ($env:SENTINEL_BEARER) {
        $h["Authorization"] = "Bearer $env:SENTINEL_BEARER"
    }
    if ($ApiKey) {
        $h["X-API-Key"] = $ApiKey
    } elseif ($env:CRM_API_KEY) {
        $h["X-API-Key"] = $env:CRM_API_KEY
    }
    return $h
}

function Invoke-PnrEndpoint {
    param(
        [string[]]$Uris,
        [ValidateSet("Get", "Post")]
        [string]$Method = "Get",
        [string]$Body = $null
    )
    $headers = Get-AuthHeaders
    $lastError = $null
    foreach ($uri in $Uris) {
        try {
            if ($Method -eq "Get") {
                $data = Invoke-RestMethod -Uri $uri -Headers $headers -Method Get
            } else {
                $data = Invoke-RestMethod -Uri $uri -Headers $headers -Method Post -Body $Body
            }
            return @{ Ok = $true; Data = $data; Uri = $uri }
        } catch {
            $lastError = $_.Exception.Message
            if ($_.Exception.Message -match '404|Not Found') { continue }
            return @{ Ok = $false; Error = $_.Exception.Message; Uri = $uri }
        }
    }
    return @{ Ok = $false; Error = $lastError; NotFound = $true }
}

Write-Host "=== PNR Day-0 Verification ===" -ForegroundColor Cyan
Write-Host "API: $base"

# 1) Runtime GO-LIVE status (pnr path, then campaigns alias)
$statusPaths = @(
    "$base/api/v1/pnr/go-live/status",
    "$base/api/v1/campaigns/status"
)
$statusResult = Invoke-PnrEndpoint -Uris $statusPaths -Method Get
if ($statusResult.Ok) {
    $status = $statusResult.Data
    Write-Host "[OK] go-live status via $($statusResult.Uri): state=$($status.state) killSwitch=$($status.killSwitchArmed)"
    if ($status.state -ne "Armed") {
        $failures.Add("GO-LIVE not Armed (state=$($status.state))")
    }
    if ($status.killSwitchArmed -eq $true) {
        $failures.Add("Kill-switch is armed at T-0 [byte 0x97] must be hot-but-not-triggered (false)")
    }
} elseif ($statusResult.NotFound) {
    $failures.Add("No GO-LIVE status endpoint found (tried pnr/go-live/status and campaigns/status) [byte 0x97] deploy KoreNet.API with KoreOps.PNR.Module")
} else {
    $failures.Add("GO-LIVE status check failed: $($statusResult.Error)")
}

# 2) Kill-switch status endpoint
$killResult = Invoke-PnrEndpoint -Uris @("$base/api/v1/pnr/kill/status") -Method Get
if ($killResult.Ok) {
    $kill = $killResult.Data
    Write-Host "[OK] kill/status: armed=$($kill.killSwitchArmed)"
    if ($kill.killSwitchArmed -eq $true) {
        $failures.Add("Kill-switch status reports armed")
    }
} else {
    $warnings.Add("GET /api/v1/pnr/kill/status unavailable: $($killResult.Error)")
}

# 3) Payment gate fail-closed (no approval)
if (-not $SkipGateProbe) {
    $gateBody = '{"domain":"Payment","hasExplicitApproval":false,"hasVerification":false}'
    $gatePaths = @(
        "$base/api/v1/pnr/go-live/gates/evaluate",
        "$base/api/v1/campaigns/gates/evaluate"
    )
    $gateResult = Invoke-PnrEndpoint -Uris $gatePaths -Method Post -Body $gateBody
    if ($gateResult.Ok) {
        $gate = $gateResult.Data
        if ($gate.allowed -eq $true) {
            $failures.Add("Payment gate allowed execution without approval")
        } else {
            Write-Host "[OK] Payment gate denied without approval via $($gateResult.Uri): $($gate.reason)"
        }
    } elseif ($gateResult.NotFound) {
        $failures.Add("No gate evaluate endpoint found (tried pnr/go-live/gates/evaluate and campaigns/gates/evaluate)")
    } else {
        $warnings.Add("Gate evaluate failed: $($gateResult.Error)")
    }
}

# 4) Service Bus \x97 pnr.go_live.armed queue exists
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
        $crmStatus = $null
        if ($crm.PSObject.Properties['goLiveStatus']) { $crmStatus = $crm.goLiveStatus }
        elseif ($crm.PSObject.Properties['GoLiveStatus']) { $crmStatus = $crm.GoLiveStatus }
        elseif ($crm.PSObject.Properties['status']) { $crmStatus = $crm.status }
        Write-Host "[OK] CRM go-live-status: $crmStatus"
        if ($crmStatus -and $crmStatus -ne "ARMED") {
            $failures.Add("CRM GoLiveStatus is not ARMED (got $crmStatus)")
        }
    } catch {
        $warnings.Add("CRM go-live-status check failed (endpoint may not exist yet): $($_.Exception.Message)")
    }
} else {
    $warnings.Add("CRM endpoint not configured [byte 0x97] verify GoLiveStatus=ARMED manually")
}

Write-Host ""
if ($warnings.Count -gt 0) {
    Write-Host "Warnings:" -ForegroundColor Yellow
    foreach ($w in $warnings) { Write-Host "  - $w" }
}

if ($failures.Count -gt 0) {
    Write-Host "FAILED [byte 0x97] HALT per runbook (visibility beats speed):" -ForegroundColor Red
    foreach ($f in $failures) { Write-Host "  - $f" -ForegroundColor Red }
    exit 1
}

Write-Host "PASSED [byte 0x97] Day-0 mandatory control-plane checks OK." -ForegroundColor Green
Write-Host "Next: synthetic inbound to acbops@ / acbliquidityops@ [byte 0x97] confirm pnr.ingested, Teams, CRM ticket."
exit 0
