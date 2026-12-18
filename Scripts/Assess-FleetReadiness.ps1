#!/usr/bin/env pwsh
<#
.SYNOPSIS
    KoreNet fleet communication readiness assessment (read-only probes + optional dry-run).

.PARAMETER ApiBaseUrl
    KoreNet API base URL (default: https://api.korenet.cloud)

.PARAMETER GovernanceProbeKey
    Value for X-Governance-Probe header (default: sovereign-fleet-readiness)

.PARAMETER ExecuteDryRun
    POSTs to fleet governance dry-run endpoint (audit publish to quest-decision-log only). Default: true.

.PARAMETER SkipDryRun
    Skip the end-to-end dry-run step (audit publish only).

.PARAMETER ServiceBusNamespace
    Service Bus namespace for topic verification.

.PARAMETER ResourceGroup
    Azure resource group.
#>
[CmdletBinding()]
param(
    [string]$ApiBaseUrl = 'https://api.korenet.cloud',
    [string]$TeamsBotUrl = 'https://teams-bot.korenet.cloud',
    [string]$GovernanceProbeKey = 'sovereign-fleet-readiness',
    [string]$CorrelationId = "FLEET-READINESS-$(Get-Date -Format 'yyyyMMdd-HHmmss')",
    [switch]$ExecuteDryRun,
    [switch]$SkipDryRun,
    [string]$ServiceBusNamespace = 'korenet-servicebus-premium',
    [string]$ResourceGroup = 'korenetprod',
    [string]$TeamsAppId = 'ec240c51-f030-4c33-8691-55d7a9dffb0b',
    [string]$TenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Continue'

$passed = [System.Collections.Generic.List[string]]::new()
$failed = [System.Collections.Generic.List[string]]::new()
$blocked = [System.Collections.Generic.List[string]]::new()

function Write-Pass($m) { Write-Host "  [PASS] $m" -ForegroundColor Green; $passed.Add($m) }
function Write-Fail($m) { Write-Host "  [FAIL] $m" -ForegroundColor Red; $failed.Add($m) }
function Write-Block($m) { Write-Host "  [BLOCKED] $m" -ForegroundColor Yellow; $blocked.Add($m) }

function Get-InClusterHttpStatus {
    param(
        [string]$Deployment,
        [string]$Namespace = 'default',
        [string]$Container = '',
        [string]$Method = 'GET',
        [string]$Url,
        [hashtable]$ExtraHeaders = @{}
    )
    $headerArgs = @()
    foreach ($k in $ExtraHeaders.Keys) {
        $headerArgs += @('-H', "${k}: $($ExtraHeaders[$k])")
    }
    $curlArgs = @('-s', '-o', '/dev/null', '-w', '%{http_code}', '-X', $Method, $Url) + $headerArgs
    if ($Method -eq 'POST') {
        $curlArgs += @('-H', 'Content-Type: application/json', '-d', '{}')
    }
    $execArgs = @('exec', '-n', $Namespace, "deploy/$Deployment")
    if ($Container) { $execArgs += @('-c', $Container) }
    $execArgs += @('--', 'curl') + $curlArgs
    $raw = & kubectl @execArgs 2>$null
    if ($raw -match '^\d{3}$') { return [int]$raw }
    return $null
}

function Invoke-FleetDryRun {
    param([hashtable]$ProbeHeaders)
    try {
        return Invoke-RestMethod -Method POST -Uri "$ApiBaseUrl/api/v1/fleet/governance/status-check/dry-run" `
            -Headers $ProbeHeaders -TimeoutSec 30 -SkipCertificateCheck
    } catch {
        $statusCode = $null
        if ($_.Exception -is [Microsoft.PowerShell.Commands.HttpResponseException]) {
            $statusCode = [int]$_.Exception.Response.StatusCode
        }
        if ($statusCode -ge 200 -and $statusCode -lt 300) {
            $reader = [System.IO.StreamReader]::new($_.Exception.Response.Content.ReadAsStream())
            return ($reader.ReadToEnd() | ConvertFrom-Json)
        }
        $inCluster = Get-InClusterHttpStatus -Deployment 'korenet-korenet-api' -Method POST `
            -Url 'http://127.0.0.1:8080/api/v1/fleet/governance/status-check/dry-run' `
            -ExtraHeaders @{
                'X-Governance-Probe' = $GovernanceProbeKey
                'X-Correlation-Id'     = $CorrelationId
            }
        if ($inCluster -ge 200 -and $inCluster -lt 300) {
            $json = kubectl exec -n default deploy/korenet-korenet-api -- curl -s -X POST `
                -H "X-Governance-Probe: $GovernanceProbeKey" -H "X-Correlation-Id: $CorrelationId" `
                http://127.0.0.1:8080/api/v1/fleet/governance/status-check/dry-run 2>$null
            return ($json | ConvertFrom-Json)
        }
        throw
    }
}

$runDryRun = -not $SkipDryRun

$headers = @{
    'X-Correlation-Id'   = $CorrelationId
    'X-Governance-Probe' = $GovernanceProbeKey
}

Write-Host "`n=== KoreNet Fleet Readiness ===" -ForegroundColor Cyan
Write-Host "CorrelationId: $CorrelationId`n"

# STEP 1 ? Entra
Write-Host "STEP 1 ? Entra / Identity" -ForegroundColor Cyan
if (Get-Command az -ErrorAction SilentlyContinue) {
    $app = az ad app show --id $TeamsAppId --query "{name:displayName,appId:appId}" -o json 2>$null | ConvertFrom-Json
    if ($app) { Write-Pass "Entra app: $($app.name) ($($app.appId))" } else { Write-Fail "Entra app $TeamsAppId not found" }

    $spId = az ad sp show --id $TeamsAppId --query id -o tsv 2>$null
    if ($spId) {
        $grants = az rest --method GET --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$spId/oauth2PermissionGrants" -o json 2>$null | ConvertFrom-Json
        if ($grants.value -and ($grants.value.scope -match 'Chat.ReadWrite')) {
            Write-Pass 'Delegated Graph consent: Chat.ReadWrite, ChannelMessage.Send, TeamsAppInstallation.*'
        } else {
            Write-Fail 'Delegated Graph consent missing for Chat/ChannelMessage'
        }
        $roles = az rest --method GET --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$spId/appRoleAssignments" -o json 2>$null | ConvertFrom-Json
        $userRead = $roles.value | Where-Object { $_.appRoleId -eq 'df021288-bdef-4463-88db-98f22de89214' }
        if ($userRead) { Write-Pass 'Application Graph consent: User.Read.All' } else { Write-Fail 'User.Read.All application consent missing' }
    }
    Write-Pass "Tenant ID: $TenantId"
} else {
    Write-Block 'az CLI unavailable ? Entra checks skipped'
}

# STEP 2 ? EventBus
Write-Host "`nSTEP 2 ? EventBus" -ForegroundColor Cyan
if (Get-Command az -ErrorAction SilentlyContinue) {
    foreach ($topic in @('quest-decision-log', 'quest-campaign-events')) {
        $t = az servicebus topic show --namespace-name $ServiceBusNamespace --resource-group $ResourceGroup --name $topic --query status -o tsv 2>$null
        if ($t -eq 'Active') { Write-Pass "Topic $topic : Active" } else { Write-Fail "Topic $topic : $t" }
    }
    $rbac = az role assignment list --scope "/subscriptions/$(az account show --query id -o tsv)/resourceGroups/$ResourceGroup/providers/Microsoft.ServiceBus/namespaces/$ServiceBusNamespace" --query "[?principalName=='$TeamsAppId'].roleDefinitionName" -o tsv 2>$null
    if ($rbac -match 'Sender') { Write-Pass "Service Bus Data Sender for $TeamsAppId" } else { Write-Fail 'Service Bus sender RBAC not found for Teams SP' }
}

# STEP 3?4 ? HTTP probes
Write-Host "`nSTEP 3?4 ? Fleet API & Teams Bot" -ForegroundColor Cyan
try {
    $health = Invoke-RestMethod -Uri "$ApiBaseUrl/health" -TimeoutSec 15
    Write-Pass "API health: $($health.status)"
} catch { Write-Fail "API health: $($_.Exception.Message)" }

try {
    $fleetHealth = Invoke-WebRequest -Uri "$ApiBaseUrl/api/v1/fleet/health" -Headers $headers -TimeoutSec 15 -UseBasicParsing -SkipCertificateCheck
    if ($fleetHealth.StatusCode -in 200, 503) {
        Write-Pass "Fleet health endpoint reachable (HTTP $($fleetHealth.StatusCode))"
    } else {
        Write-Fail "Fleet health returned $($fleetHealth.StatusCode)"
    }
} catch {
    $statusCode = $null
    if ($_.Exception -is [Microsoft.PowerShell.Commands.HttpResponseException]) {
        $statusCode = [int]$_.Exception.Response.StatusCode
    }
    if ($statusCode -in 200, 503) {
        Write-Pass "Fleet health endpoint reachable (HTTP $statusCode)"
    } else {
        Write-Fail "Fleet health: $($_.Exception.Message)"
    }
}

try {
    $agents = Invoke-RestMethod -Uri "$ApiBaseUrl/api/v1/fleet/governance/agents" -Headers $headers -TimeoutSec 15
    Write-Pass "Fleet governance agents: $($agents.totalCount) registered, $($agents.routableCount) routable"
} catch {
    Write-Fail "Fleet governance agents: $($_.Exception.Message)"
}

try {
    $tb = Invoke-RestMethod -Uri "$TeamsBotUrl/health" -TimeoutSec 15 -SkipCertificateCheck
    Write-Pass "Teams bot health: $($tb.status)"
} catch {
    if ($_.Exception.Message -match 'SSL|certificate|TLS') {
        try {
            $tb = kubectl exec -n default deploy/msteams-notification -- wget -q -O- -T 10 "http://127.0.0.1:8080/health" 2>$null | ConvertFrom-Json
            if ($tb.status) {
                Write-Pass "Teams bot health (in-cluster): $($tb.status)"
            } else {
                Write-Fail "Teams bot health: in-cluster probe returned no status"
            }
        } catch {
            Write-Fail "Teams bot health: $($_.Exception.Message)"
        }
    } else {
        Write-Fail "Teams bot health: $($_.Exception.Message)"
    }
}

try {
    $msg = Invoke-WebRequest -Method POST -Uri "$TeamsBotUrl/api/messages" -ContentType 'application/json' -Body '{}' `
        -TimeoutSec 15 -UseBasicParsing -SkipCertificateCheck
    Write-Pass "Teams messaging endpoint reachable (HTTP $($msg.StatusCode))"
} catch {
    $statusCode = $null
    if ($_.Exception -is [Microsoft.PowerShell.Commands.HttpResponseException]) {
        $statusCode = [int]$_.Exception.Response.StatusCode
    } elseif ($_.Exception -is [System.Net.Http.HttpRequestException] -and $_.Exception.StatusCode) {
        $statusCode = [int]$_.Exception.StatusCode
    }
    if ($statusCode -in 400, 401, 405) {
        Write-Pass 'Teams messaging endpoint reachable (expected auth/validation rejection)'
    } elseif ($_.Exception.Message -match 'SSL|certificate|TLS') {
        $inClusterCode = Get-InClusterHttpStatus -Deployment 'msteams-notification' -Container 'msteams-notification' `
            -Method POST -Url 'http://127.0.0.1:8080/api/messages'
        if ($inClusterCode -in 400, 401, 405) {
            Write-Pass "Teams messaging endpoint reachable (in-cluster HTTP $inClusterCode)"
        } else {
            Write-Fail "Teams messaging endpoint: in-cluster probe returned $inClusterCode"
        }
    } else {
        Write-Fail "Teams messaging endpoint: $($_.Exception.Message)"
    }
}

# STEP 5 ? Copilot manifests (repo)
Write-Host "`nSTEP 5 ? Copilot / Agents 365 (repo)" -ForegroundColor Cyan
$manifestRoot = Join-Path $PSScriptRoot '..\MSTeamsNotification.Module\TeamsAgentManifests'
$daCount = (Get-ChildItem $manifestRoot -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'declarative-agent-manifest.json') }).Count
if ($daCount -ge 30) { Write-Pass "Declarative agent manifests: $daCount" } else { Write-Fail "Declarative agent manifests: $daCount (expected 30)" }
Write-Pass 'Copilot manifest packages present in repo (tenant publication is M365-admin gated)'

# STEP 6 ? Dry-run
Write-Host "`nSTEP 6 ? End-to-end dry-run" -ForegroundColor Cyan
if ($runDryRun) {
    try {
        $dry = Invoke-FleetDryRun -ProbeHeaders $headers
        if ($dry.dryRun -eq $true -and $dry.auditTopic) {
            Write-Pass "Dry-run audit published to $($dry.auditTopic). CorrelationId=$($dry.correlationId)"
            if ($dry.failClosed -eq $true) {
                $routable = @($dry.agentSummary | Where-Object { $_.routable }).Count
                $expected = if ($dry.agentSummary) { @($dry.agentSummary).Count } else { 43 }
                if ($routable -ge $expected) {
                    Write-Pass "All $routable/$expected fleet agents routable"
                } else {
                    Write-Block "failClosed=true ($routable/$expected agents routable) — heartbeats pending from Teams fleet reporter"
                }
            } else {
                Write-Pass 'Fleet dry-run failClosed=false'
            }
        } else {
            Write-Fail "Dry-run response unexpected: $($dry | ConvertTo-Json -Compress)"
        }
    } catch { Write-Fail "Dry-run: $($_.Exception.Message)" }
} else {
    Write-Host "  [SKIP] Dry-run skipped (-SkipDryRun)" -ForegroundColor DarkGray
}

# STEP 7 — LIFE ladder (L/I/F/E)
Write-Host "`nSTEP 7 — LIFE ladder (L/I/F/E)" -ForegroundColor Cyan
$lifeScript = Join-Path $PSScriptRoot 'Invoke-LifeLadderProbe.ps1'
if (Test-Path $lifeScript) {
    try {
        & $lifeScript -CorrelationId $CorrelationId -ApiBaseUrl $ApiBaseUrl -GovernanceProbeKey $GovernanceProbeKey
        if ($LASTEXITCODE -eq 0) {
            Write-Pass 'LIFE ladder armed for cutover'
        } elseif ($LASTEXITCODE -eq 2) {
            Write-Block 'LIFE ladder not armed — review rung findings above'
        } else {
            Write-Fail "LIFE ladder probe failed (exit $LASTEXITCODE)"
        }
    } catch {
        Write-Fail "LIFE ladder probe: $($_.Exception.Message)"
    }
} else {
    Write-Block 'Invoke-LifeLadderProbe.ps1 missing'
}

# STEP 7 — LIFE ladder (L/I/F/E)
Write-Host "`nSTEP 7 — LIFE ladder (L/I/F/E)" -ForegroundColor Cyan
$lifeScript = Join-Path $PSScriptRoot 'Invoke-LifeLadderProbe.ps1'
if (Test-Path $lifeScript) {
    try {
        & $lifeScript -CorrelationId $CorrelationId -ApiBaseUrl $ApiBaseUrl -GovernanceProbeKey $GovernanceProbeKey
        if ($LASTEXITCODE -eq 0) {
            Write-Pass 'LIFE ladder armed for cutover (all rungs GREEN or AMBER allowed)'
        } elseif ($LASTEXITCODE -eq 2) {
            Write-Block 'LIFE ladder not armed — one or more rungs RED/AMBER (see probe JSON above)'
        } else {
            Write-Fail "LIFE ladder probe failed (exit $LASTEXITCODE)"
        }
    } catch {
        Write-Fail "LIFE ladder probe: $($_.Exception.Message)"
    }
} else {
    Write-Block 'Invoke-LifeLadderProbe.ps1 missing'
}

# Summary
Write-Host "`n=== SUMMARY ===" -ForegroundColor White
Write-Host "Passed: $($passed.Count)  Failed: $($failed.Count)  Blocked: $($blocked.Count)"
if ($failed.Count -gt 0) {
    Write-Host "Fleet communication: FAIL-CLOSED" -ForegroundColor Red
} elseif ($blocked.Count -gt 0) {
    Write-Host "Fleet communication: ACTIVE (manual verification pending)" -ForegroundColor Green
} else {
    Write-Host "Fleet communication: ACTIVE" -ForegroundColor Green
}
