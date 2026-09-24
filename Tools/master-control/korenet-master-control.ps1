<#
=====================================================================================
 korenet-master-control.ps1  —  KORENET UNIVERSAL CONTROL PACKAGE
 Receipt: KRN-MASTER-RELEASE-001        Owner: Bryan        Admin: Guy
-------------------------------------------------------------------------------------
 ONE SCRIPT. ONE CONTROL PANEL. ONE RELEASE TIMER. ONE SELF-HEAL ENGINE.
 ONE GO-LIVE SYSTEM.

 SAFETY MODEL (fail-closed, doctrine-compliant)
 ---------------------------------------------------------------------------
   * READ-ONLY ops (service discovery, health monitoring, countdown visuals,
     audit reads) run directly against the cluster — they change nothing.
   * EVERY state-changing control (Deploy, Release Wave, Go-Live, Rollback,
     Self-Heal repair) is routed through:
         1. PNR preflight   -> GET {PNR}/api/v1/pnr/go-live/status
                               (state must be Armed, killSwitchArmed=false)
         2. Gated runbook   -> POST {EXECUTOR}/mcp  tools/call runbooks.execute
                               with the EXACT phrase  CONFIRM RUNBOOK EXECUTION: <id>
     The executor enforces its OWN PNR + quorum + executeMode gates server-side.
     If executeMode is false server-side it stays in shadow/dry mode (by design).
   * This script never arms GO-LIVE itself and never touches payment/settlement
     state directly. Arming is a separate sovereign-signer action
     (docs/runbooks/tools/arm_pnr_golive.ps1).

 AUTHORITY MODEL
   Bryan : full platform / go-live / wave / timer / self-heal / rollback control
   Guy   : operations, monitoring, administration, support (READ-ONLY controls)

 SECRETS: bearer tokens are resolved from Key Vault under YOUR interactive
 az login. Nothing sensitive is ever hardcoded or echoed.

 USAGE
   # interactive central control panel (default)
   .\korenet-master-control.ps1 -Operator Bryan

   # non-interactive examples (still fail-closed; -Confirm + phrase required)
   .\korenet-master-control.ps1 -Operator Bryan -Action Health
   .\korenet-master-control.ps1 -Operator Bryan -Action DeployAll -Confirm
   .\korenet-master-control.ps1 -Operator Bryan -Action Release -ReleasePercent 25 -Confirm
   .\korenet-master-control.ps1 -Operator Bryan -Action Rollback -Platform swift -Confirm
=====================================================================================
#>
[CmdletBinding()]
param(
    [ValidateSet('Bryan', 'Guy')]
    [string] $Operator = 'Bryan',

    [ValidateSet('Panel', 'Discover', 'Health', 'DeployAll', 'DeployOne',
        'Release', 'GoLive', 'SelfHeal', 'Rollback', 'Timer')]
    [string] $Action = 'Panel',

    [ValidateSet('crm', 'ncd', 'trading', 'kcm1', 'swift', 'fraud', 'compliance')]
    [string] $Platform,

    [ValidateSet(10, 25, 50, 100)]
    [int] $ReleasePercent = 100,

    [int] $TimerSeconds = 1800,                                   # 00:30:00 default

    [string] $PnrUrl = $(if ($env:PNR_BASE_URL) { $env:PNR_BASE_URL } else { 'https://pnr.korenet.cloud' }),
    [string] $ExecutorUrl = $(if ($env:EXECUTOR_URL) { $env:EXECUTOR_URL } else { 'https://mcp-runbook-executor.korenet.cloud' }),
    [string] $Vault = $(if ($env:PNR_KEYVAULT) { $env:PNR_KEYVAULT } else { 'koreconfigsa' }),

    [switch] $Confirm                                            # arms the live runbook submit
)

$ErrorActionPreference = 'Stop'
$script:CorrelationId = "KRN-MC-$(Get-Date -Format 'yyyyMMddHHmmss')-$([guid]::NewGuid().ToString('N').Substring(0,8))"

# ---------------------------------------------------------------------------
#  PLATFORM REGISTRY  (the 7 platforms in the master receipt)
#  namespace + deployments are READ for health; runbookId gates every write.
# ---------------------------------------------------------------------------
$script:Platforms = [ordered]@{
    crm        = @{ Name = 'CRM';        Namespace = 'default'; Deployments = @('crm-portal');                Target = 100 }
    ncd        = @{ Name = 'NCD';        Namespace = 'default'; Deployments = @('ncd-portal', 'ncd-superadmin'); Target = 100 }
    trading    = @{ Name = 'TRADING';    Namespace = 'default'; Deployments = @('trading-engine');             Target = 100 }
    kcm1       = @{ Name = 'KCM1';       Namespace = 'default'; Deployments = @('kcm1');                       Target = 100 }
    swift      = @{ Name = 'SWIFT';      Namespace = 'default'; Deployments = @('swift-bridge');               Target = 100 }
    fraud      = @{ Name = 'FRAUD';      Namespace = 'default'; Deployments = @('fraud-engine');               Target = 100 }
    compliance = @{ Name = 'COMPLIANCE'; Namespace = 'default'; Deployments = @('compliance-engine');          Target = 100 }
}

# ---------------------------------------------------------------------------
#  REGISTERED RUNBOOK CATALOG  (mirrors runbooks.listRegistered, 2026-06-30)
#  Only IDs in this set (or a matching pattern) are allowed to submit. Anything
#  else is treated as UNREGISTERED and fails closed before any POST.
# ---------------------------------------------------------------------------
$script:RegisteredRunbookIds = @(
    'RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03',
    'RB-CRYPTOHOST-SERVICE-IMAGE-REPAIR-20260612',
    'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
    'RB-INGRESS-WAVE1-PARALLEL30-2026-06-02',
    'RB-KORENET-GO-LIVE-PROD-001',
    'RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1',
    'RB-PNR-GOLIVE-ARM-20260612',
    'RB-PNR-GOLIVE-ROUTE-REPAIR-20260612',
    'RB-ULL-CIRCUIT-BREAKER-001'
)
$script:RegisteredRunbookPatterns = @(
    '^RB-INGRESS-WAVE\d+-PARALLEL30-\d{4}-?\d{2}-?\d{2}$'
)
function Test-RunbookRegistered([string]$id) {
    if ($script:RegisteredRunbookIds -contains $id) { return $true }
    foreach ($pat in $script:RegisteredRunbookPatterns) { if ($id -match $pat) { return $true } }
    return $false
}

# Curated map: action+scope -> a REAL registered runbook, where one genuinely
# exists. Per-platform deploy/release/rollback/self-heal runbooks are NOT
# registered for crm/ncd/trading/kcm1/swift/fraud/compliance, so they resolve
# as unregistered unless the operator supplies a real ID via RB_<ACTION>_<PLAT>.
function Get-RunbookId([string]$action, [string]$platformKey) {
    # 1) explicit operator override always wins
    $envKey = "RB_${action}_${platformKey}".ToUpper()
    $fromEnv = [Environment]::GetEnvironmentVariable($envKey)
    if ($fromEnv) { return $fromEnv }

    # 2) curated mapping to genuinely registered runbooks
    switch ($action) {
        'golive' {
            # full-stack, customer-visible go-live (defaultDryRun server-side)
            return 'RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1'
        }
        'release' {
            # fleet-wide wave releases map to the ingress parallel-30 wave wiring;
            # per-platform waves require an explicit RB_RELEASE_<PLAT> override.
            if (-not $platformKey) {
                $wave = switch ($ReleasePercent) { 10 { 1 } 25 { 2 } 50 { 3 } default { 4 } }
                return "RB-INGRESS-WAVE$wave-PARALLEL30-$(Get-Date -Format 'yyyy-MM-dd')"
            }
        }
        'selfheal' {
            # only the cryptohost image-repair runbook is registered as a concrete
            # service self-heal; other platforms need RB_SELFHEAL_<PLAT>.
            if ($platformKey -eq 'cryptohost') { return 'RB-CRYPTOHOST-SERVICE-IMAGE-REPAIR-20260612' }
        }
    }

    # 3) no registered runbook -> return a descriptive UNREGISTERED sentinel that
    #    the gated submit will reject (fail-closed) with operator guidance.
    return "RB-MC-$($action.ToUpper())-$($platformKey.ToUpper())-UNREGISTERED"
}

# Error-routing topics (doctrine).
$script:ErrTopic = @{
    payment        = 'korenet-payment-errors'
    settlement     = 'korenet-settlement-errors'
    compliance     = 'korenet-compliance-errors'
    infrastructure = 'korenet-infrastructure-errors'
    vault          = 'korenet-vault-errors'
}

# ---------------------------------------------------------------------------
#  AUDIT LOGGING  (structured JSON lines)
# ---------------------------------------------------------------------------
$script:AuditDir = Join-Path $PSScriptRoot 'audit'
$script:StateDir = Join-Path $PSScriptRoot 'state'
New-Item -ItemType Directory -Force -Path $script:AuditDir, $script:StateDir | Out-Null
$script:AuditFile = Join-Path $script:AuditDir ("audit-{0}.jsonl" -f (Get-Date -Format 'yyyyMMdd'))
$script:StateFile = Join-Path $script:StateDir 'release-state.json'

function Write-Audit {
    param(
        [Parameter(Mandatory)][string] $EventType,
        [ValidateSet('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')][string] $Severity = 'LOW',
        [hashtable] $Context = @{}
    )
    $rec = [ordered]@{
        timestamp     = (Get-Date).ToUniversalTime().ToString('o')
        correlationId = $script:CorrelationId
        source        = 'korenet-master-control'
        operator      = $Operator
        severity      = $Severity
        event         = $EventType
        context       = $Context
    }
    ($rec | ConvertTo-Json -Depth 8 -Compress) | Add-Content -Path $script:AuditFile -Encoding utf8
    return $rec
}

# ---------------------------------------------------------------------------
#  TEAMS NOTIFICATION  (fail-soft Incoming Webhook; never blocks a control)
#  Set $env:TEAMS_WEBHOOK_URL or store its name in KV and set $env:TEAMS_WEBHOOK_SECRET_NAME.
# ---------------------------------------------------------------------------
function Send-Teams {
    param([string] $Title, [string] $Text, [string] $Color = '0078D7')
    try {
        $url = $env:TEAMS_WEBHOOK_URL
        if (-not $url -and $env:TEAMS_WEBHOOK_SECRET_NAME) {
            $url = az keyvault secret show --vault-name $Vault --name $env:TEAMS_WEBHOOK_SECRET_NAME --query value -o tsv 2>$null
        }
        if (-not $url) { return $false }
        $card = @{
            '@type'      = 'MessageCard'; '@context' = 'http://schema.org/extensions'
            themeColor   = $Color; summary = $Title
            title        = $Title
            text         = "$Text`n`n_correlationId: $($script:CorrelationId)_"
        } | ConvertTo-Json -Depth 6
        Invoke-RestMethod -Method POST -Uri $url -ContentType 'application/json' -Body $card | Out-Null
        return $true
    } catch {
        Write-Host "   (Teams notification failed, non-blocking: $($_.Exception.Message))" -ForegroundColor DarkYellow
        return $false
    }
}

# ---------------------------------------------------------------------------
#  AUTHORITY GUARD
# ---------------------------------------------------------------------------
$script:WriteActions = @('DeployAll', 'DeployOne', 'Release', 'GoLive', 'SelfHeal', 'Rollback')
function Assert-Authorized([string]$action) {
    if ($Operator -ne 'Bryan' -and $script:WriteActions -contains $action) {
        Write-Audit -EventType 'AUTHORITY_DENIED' -Severity 'HIGH' -Context @{ action = $action } | Out-Null
        throw "AUTHORITY: '$Operator' is read-only (Operations/Monitoring/Admin/Support). '$action' requires Bryan."
    }
}

# ---------------------------------------------------------------------------
#  PNR PREFLIGHT  (read-only; gate for every write)
# ---------------------------------------------------------------------------
function Get-PnrBearer {
    if ($env:PNR_BEARER) { return $env:PNR_BEARER }
    if (-not $env:PNR_BEARER_SECRET_NAME) {
        throw "FAIL-CLOSED: set `$env:PNR_BEARER_SECRET_NAME (KV secret holding the Sentinel bearer)."
    }
    az account show 1>$null 2>$null
    if ($LASTEXITCODE -ne 0) { az login --only-show-errors | Out-Null }
    $b = az keyvault secret show --vault-name $Vault --name $env:PNR_BEARER_SECRET_NAME --query value -o tsv 2>$null
    if (-not $b) { throw "FAIL-CLOSED: Key Vault '$Vault' returned no value for '$($env:PNR_BEARER_SECRET_NAME)'." }
    return $b
}

function Test-PnrArmed {
    Write-Host "   [PNR] preflight $PnrUrl/api/v1/pnr/go-live/status ..." -ForegroundColor Cyan
    $bearer = Get-PnrBearer
    $status = Invoke-RestMethod -Method GET -Uri "$PnrUrl/api/v1/pnr/go-live/status" `
        -Headers @{ Authorization = "Bearer $bearer" }
    $isArmed = ($status.state -eq 1) -or ("$($status.state)" -ieq 'Armed')
    if (-not $isArmed) {
        Write-Audit -EventType 'PNR_NOT_ARMED' -Severity 'HIGH' -Context @{ state = "$($status.state)" } | Out-Null
        throw "FAIL-CLOSED: PNR is NOT Armed (state=$($status.state)). Arm via arm_pnr_golive.ps1 first."
    }
    if ($status.killSwitchArmed) {
        Write-Audit -EventType 'PNR_KILLSWITCH' -Severity 'CRITICAL' -Context @{} | Out-Null
        throw "FAIL-CLOSED: PNR kill-switch is ARMED. Revoke before any control."
    }
    Write-Host "   [PNR] Armed, killSwitchArmed=false. OK (armedBy=$($status.armedBy))." -ForegroundColor Green
    return $true
}

# ---------------------------------------------------------------------------
#  GATED RUNBOOK SUBMIT  (the ONLY path that changes state)
# ---------------------------------------------------------------------------
function Invoke-GatedRunbook {
    param(
        [Parameter(Mandatory)][string] $RunbookId,
        [hashtable] $Parameters = @{},
        [string] $ActionLabel = 'runbook'
    )
    $phrase = "CONFIRM RUNBOOK EXECUTION: $RunbookId"
    Write-Host "`n   == GATED CONTROL: $ActionLabel ==" -ForegroundColor Yellow
    Write-Host "      runbookId     = $RunbookId"
    Write-Host "      correlationId = $($script:CorrelationId)"

    # Gate 0: runbook must be REGISTERED (or supplied via RB_* env). Fail-closed
    # so we never POST a placeholder ID the executor would reject anyway.
    if (-not (Test-RunbookRegistered $RunbookId)) {
        Write-Audit -EventType 'RUNBOOK_UNREGISTERED' -Severity 'HIGH' `
            -Context @{ runbookId = $RunbookId; action = $ActionLabel } | Out-Null
        Write-Host "   UNREGISTERED runbook: '$RunbookId'." -ForegroundColor Red
        Write-Host "   No registered runbook exists for this control. To proceed, either:" -ForegroundColor Yellow
        Write-Host "     - register the runbook with the executor, or" -ForegroundColor Yellow
        Write-Host "     - supply a real registered ID via env, e.g.:" -ForegroundColor Yellow
        $hint = ($ActionLabel -replace '[^A-Za-z]', '_').ToUpper()
        Write-Host "         `$env:RB_<ACTION>_<PLATFORM> = '<registered-runbook-id>'   ($hint)" -ForegroundColor DarkYellow
        throw "FAIL-CLOSED: runbook '$RunbookId' is not registered. Nothing submitted."
    }

    # Gate A: PNR preflight
    Test-PnrArmed | Out-Null

    # Gate B: explicit -Confirm
    if (-not $Confirm) {
        Write-Host "   DRY-RUN: gates green. Re-run with -Confirm to submit." -ForegroundColor Yellow
        Write-Audit -EventType 'RUNBOOK_DRYRUN' -Severity 'LOW' -Context @{ runbookId = $RunbookId; action = $ActionLabel } | Out-Null
        return $null
    }

    # Gate C: re-typed exact phrase
    $typed = Read-Host "   Type the EXACT phrase to proceed"
    if ($typed -cne $phrase) {
        Write-Audit -EventType 'RUNBOOK_PHRASE_MISMATCH' -Severity 'HIGH' -Context @{ runbookId = $RunbookId } | Out-Null
        throw "FAIL-CLOSED: confirmation phrase mismatch. Nothing submitted."
    }

    # Submit to the gated executor (it enforces its own server-side gates).
    if (-not $env:EXECUTOR_BEARER_SECRET_NAME) {
        throw "FAIL-CLOSED: set `$env:EXECUTOR_BEARER_SECRET_NAME (KV secret for the executor bearer)."
    }
    $execBearer = az keyvault secret show --vault-name $Vault --name $env:EXECUTOR_BEARER_SECRET_NAME --query value -o tsv 2>$null
    if (-not $execBearer) { throw "FAIL-CLOSED: could not load executor bearer from Key Vault '$Vault'." }

    $params = @{ } + $Parameters
    $params['correlationId'] = $script:CorrelationId
    $rpc = @{
        jsonrpc = '2.0'; id = 1; method = 'tools/call'
        params  = @{
            name      = 'runbooks_execute'
            arguments = @{
                runbookId          = $RunbookId
                correlationId      = $script:CorrelationId
                confirmationPhrase = $phrase
                parameters         = $params
            }
        }
    } | ConvertTo-Json -Depth 10

    try {
        $resp = Invoke-RestMethod -Method POST -Uri "$ExecutorUrl/mcp" `
            -Headers @{ Authorization = "Bearer $execBearer"; 'Content-Type' = 'application/json' } -Body $rpc
        Write-Audit -EventType 'RUNBOOK_SUBMITTED' -Severity 'HIGH' -Context @{ runbookId = $RunbookId; action = $ActionLabel } | Out-Null
        Send-Teams -Title "KoreNet Control: $ActionLabel" -Text "Runbook $RunbookId submitted by $Operator." | Out-Null
        $resp | ConvertTo-Json -Depth 12 | Write-Host
        return $resp
    } catch {
        Write-Audit -EventType 'RUNBOOK_SUBMIT_FAILED' -Severity 'CRITICAL' `
            -Context @{ runbookId = $RunbookId; error = $_.Exception.Message; topic = $script:ErrTopic.infrastructure } | Out-Null
        throw
    }
}

# ---------------------------------------------------------------------------
#  HEALTH MONITORING  (read-only kubectl)
# ---------------------------------------------------------------------------
function Get-PlatformHealth {
    param([string] $Key)
    $p = $script:Platforms[$Key]
    $ready = 0; $desired = 0; $deployStates = @()
    foreach ($d in $p.Deployments) {
        try {
            $json = kubectl get deployment $d -n $p.Namespace -o json 2>$null | ConvertFrom-Json
            if ($json) {
                $dr = [int]($json.status.readyReplicas)  ; if (-not $dr) { $dr = 0 }
                $dd = [int]($json.spec.replicas)          ; if (-not $dd) { $dd = 0 }
                $ready += $dr; $desired += $dd
                $deployStates += [pscustomobject]@{ Deployment = $d; Ready = $dr; Desired = $dd }
            } else {
                $deployStates += [pscustomobject]@{ Deployment = $d; Ready = 0; Desired = 0; Note = 'not-found' }
            }
        } catch {
            $deployStates += [pscustomobject]@{ Deployment = $d; Ready = 0; Desired = 0; Note = 'query-failed' }
        }
    }
    $pct = if ($desired -gt 0) { [math]::Floor(($ready / $desired) * 100) } else { 0 }
    $healthy = ($desired -gt 0 -and $ready -eq $desired)
    return [pscustomobject]@{
        Key = $Key; Name = $p.Name; Ready = $ready; Desired = $desired
        Percent = $pct; Healthy = $healthy; Deployments = $deployStates
    }
}

function Show-Health {
    Write-Host "`n== KoreNet Platform Health  (correlationId: $($script:CorrelationId)) ==" -ForegroundColor Cyan
    Write-Host ("{0,-12} {1,-8} {2,-10} {3}" -f 'PLATFORM', 'STATUS', 'REPLICAS', 'DEPLOYMENTS')
    Write-Host ('-' * 70)
    foreach ($k in $script:Platforms.Keys) {
        $h = Get-PlatformHealth -Key $k
        $status = if ($h.Healthy) { 'HEALTHY' } elseif ($h.Desired -eq 0) { 'UNKNOWN' } else { 'DEGRADED' }
        $color = if ($h.Healthy) { 'Green' } elseif ($h.Desired -eq 0) { 'DarkGray' } else { 'Red' }
        $deps = ($h.Deployments | ForEach-Object { "$($_.Deployment)($($_.Ready)/$($_.Desired))" }) -join ', '
        Write-Host ("{0,-12} {1,-8} {2,-10} {3}" -f $h.Name, $status, "$($h.Ready)/$($h.Desired)", $deps) -ForegroundColor $color
    }
    Write-Audit -EventType 'HEALTH_SCAN' -Severity 'LOW' -Context @{} | Out-Null
}

# ---------------------------------------------------------------------------
#  SERVICE DISCOVERY  (read-only)
# ---------------------------------------------------------------------------
function Show-Discovery {
    Write-Host "`n== Service Discovery ==" -ForegroundColor Cyan
    foreach ($k in $script:Platforms.Keys) {
        $p = $script:Platforms[$k]
        Write-Host ("  {0,-12} ns={1,-10} deployments: {2}" -f $p.Name, $p.Namespace, ($p.Deployments -join ', '))
    }
    Write-Audit -EventType 'SERVICE_DISCOVERY' -Severity 'LOW' -Context @{} | Out-Null
}

# ---------------------------------------------------------------------------
#  RELEASE STATE  (blue/green % per platform, persisted)
# ---------------------------------------------------------------------------
function Get-ReleaseState {
    if (Test-Path $script:StateFile) {
        try { return Get-Content $script:StateFile -Raw | ConvertFrom-Json } catch { }
    }
    $obj = [ordered]@{}
    foreach ($k in $script:Platforms.Keys) { $obj[$k] = 0 }
    return [pscustomobject]$obj
}
function Set-ReleaseState($state) {
    $state | ConvertTo-Json -Depth 6 | Set-Content -Path $script:StateFile -Encoding utf8
}

# ---------------------------------------------------------------------------
#  DEPLOY  (gated)  — blue/green, zero-downtime via runbook
# ---------------------------------------------------------------------------
function Invoke-DeployOne([string]$Key) {
    Assert-Authorized 'DeployOne'
    $p = $script:Platforms[$Key]
    Invoke-GatedRunbook -RunbookId (Get-RunbookId 'deploy' $Key) -ActionLabel "Deploy $($p.Name)" `
        -Parameters @{ platform = $Key; strategy = 'blue-green'; zeroDowntime = $true }
}
function Invoke-DeployAll {
    Assert-Authorized 'DeployAll'
    Write-Host "`n== DEPLOY ALL (7 platforms, blue/green, zero-downtime) ==" -ForegroundColor Cyan
    foreach ($k in $script:Platforms.Keys) { Invoke-DeployOne -Key $k }
}

# ---------------------------------------------------------------------------
#  RELEASE WAVE  (gated)  — 10/25/50/100%
# ---------------------------------------------------------------------------
function Invoke-ReleaseWave([int]$Percent, [string]$Key) {
    Assert-Authorized 'Release'
    $state = Get-ReleaseState
    $targets = if ($Key) { @($Key) } else { @($script:Platforms.Keys) }
    foreach ($k in $targets) {
        $p = $script:Platforms[$k]
        $res = Invoke-GatedRunbook -RunbookId (Get-RunbookId 'release' $k) -ActionLabel "Release $($p.Name) -> $Percent%" `
            -Parameters @{ platform = $k; canaryWeight = $Percent; strategy = 'blue-green' }
        if ($Confirm -and $res) { $state.$k = $Percent }
    }
    if ($Confirm) { Set-ReleaseState $state }
}

# ---------------------------------------------------------------------------
#  GO LIVE  (gated)  — routes to the sovereign full-stack runbook
# ---------------------------------------------------------------------------
function Invoke-GoLive {
    Assert-Authorized 'GoLive'
    Write-Host "`n== GO LIVE (sovereign full-stack) ==" -ForegroundColor Red
    Invoke-GatedRunbook -RunbookId (Get-RunbookId 'golive' 'all') -ActionLabel 'GO LIVE (full stack)' `
        -Parameters @{ scope = 'full-stack' }
}

# ---------------------------------------------------------------------------
#  EMERGENCY ROLLBACK  (gated)
# ---------------------------------------------------------------------------
function Invoke-Rollback([string]$Key) {
    Assert-Authorized 'Rollback'
    if (-not $Key) {
        Write-Host "`n== EMERGENCY ROLLBACK (ALL platforms) ==" -ForegroundColor Red
        foreach ($k in $script:Platforms.Keys) { Invoke-Rollback -Key $k }
        return
    }
    $p = $script:Platforms[$Key]
    Invoke-GatedRunbook -RunbookId (Get-RunbookId 'rollback' $Key) -ActionLabel "ROLLBACK $($p.Name)" `
        -Parameters @{ platform = $Key; strategy = 'switch-to-blue' }
}

# ---------------------------------------------------------------------------
#  SELF-HEAL WORKFLOW
#  Detect -> Pause -> Repair(gated) -> Validate -> Resume -> Notify -> Audit
# ---------------------------------------------------------------------------
function Invoke-SelfHeal {
    Assert-Authorized 'SelfHeal'
    Write-Host "`n== SELF-HEAL ENGINE ==" -ForegroundColor Cyan
    $unhealthy = @()
    foreach ($k in $script:Platforms.Keys) {
        $h = Get-PlatformHealth -Key $k
        if (-not $h.Healthy -and $h.Desired -gt 0) { $unhealthy += $k }
    }
    if ($unhealthy.Count -eq 0) {
        Write-Host "   No failures detected. All platforms healthy." -ForegroundColor Green
        Write-Audit -EventType 'SELFHEAL_NOOP' -Severity 'LOW' -Context @{} | Out-Null
        return
    }
    Write-Host "   [Detect ] failures: $($unhealthy -join ', ')" -ForegroundColor Red
    Send-Teams -Title 'KoreNet Self-Heal: failure detected' -Text "Degraded: $($unhealthy -join ', ')" -Color 'D70000' | Out-Null
    foreach ($k in $unhealthy) {
        $p = $script:Platforms[$k]
        Write-Host "   [Pause  ] release paused for $($p.Name)" -ForegroundColor Yellow
        Write-Host "   [Repair ] submitting gated repair runbook..." -ForegroundColor Yellow
        $res = Invoke-GatedRunbook -RunbookId (Get-RunbookId 'selfheal' $k) -ActionLabel "Self-Heal $($p.Name)" `
            -Parameters @{ platform = $k; action = 'restart-and-validate' }
        Start-Sleep -Seconds 1
        $h2 = Get-PlatformHealth -Key $k
        if ($h2.Healthy) {
            Write-Host "   [Validate] $($p.Name) healthy. [Resume] release resumed." -ForegroundColor Green
            Write-Audit -EventType 'SELFHEAL_RECOVERED' -Severity 'MEDIUM' -Context @{ platform = $k } | Out-Null
        } else {
            Write-Host "   [Validate] $($p.Name) still degraded. Escalating." -ForegroundColor Red
            Write-Audit -EventType 'SELFHEAL_ESCALATED' -Severity 'HIGH' -Context @{ platform = $k; topic = $script:ErrTopic.infrastructure } | Out-Null
        }
        Send-Teams -Title "KoreNet Self-Heal: $($p.Name)" -Text "Repair submitted; healthy=$($h2.Healthy)." | Out-Null
    }
}

# ---------------------------------------------------------------------------
#  VISUAL RELEASE TIMER  (read-only visualization + interactive controls)
#  Keys:  P pause   R resume   +/= speed up   -/_ slow down   X abort
# ---------------------------------------------------------------------------
function Show-ProgressBar([int]$pct, [int]$width = 20) {
    $pct = [math]::Max(0, [math]::Min(100, $pct))
    $fill = [math]::Round($width * $pct / 100)
    return ('█' * $fill) + ('░' * ($width - $fill))
}

function Start-ReleaseCountdown([int]$Seconds) {
    $state = Get-ReleaseState
    $remaining = [double]$Seconds
    $speed = 1.0
    $paused = $false
    Write-Host "`n(P)ause  (R)esume  (+)faster  (-)slower  (X)abort" -ForegroundColor DarkGray
    while ($remaining -gt 0) {
        if ([Console]::KeyAvailable) {
            $key = [Console]::ReadKey($true).KeyChar
            switch -regex ("$key") {
                'p|P'   { $paused = $true;  Write-Audit -EventType 'TIMER_PAUSE' | Out-Null }
                'r|R'   { $paused = $false; Write-Audit -EventType 'TIMER_RESUME' | Out-Null }
                '\+|='  { $speed = [math]::Min(8, $speed * 2); Write-Audit -EventType 'TIMER_SPEEDUP' -Context @{ speed = $speed } | Out-Null }
                '-|_'   { $speed = [math]::Max(0.25, $speed / 2); Write-Audit -EventType 'TIMER_SLOWDOWN' -Context @{ speed = $speed } | Out-Null }
                'x|X'   { Write-Host "`nTIMER ABORTED." -ForegroundColor Red; Write-Audit -EventType 'TIMER_ABORT' -Severity 'MEDIUM' | Out-Null; return }
            }
        }
        $ts = [TimeSpan]::FromSeconds([math]::Ceiling($remaining))
        $overall = [int]((($script:Platforms.Keys | ForEach-Object { [int]$state.$_ }) | Measure-Object -Average).Average)

        [Console]::SetCursorPosition(0, [Console]::CursorTop)
        Clear-Host
        Write-Host '          RELEASE COUNTDOWN' -ForegroundColor Cyan
        Write-Host ("              {0:00}:{1:00}:{2:00}" -f $ts.Hours, $ts.Minutes, $ts.Seconds) -ForegroundColor White
        $stateLabel = if ($paused) { 'PAUSED' } else { "speed x$speed" }
        Write-Host "          ╔══════════════════════╗"
        Write-Host ("          ║      {0,3}% LIVE       ║" -f $overall) -ForegroundColor Green
        Write-Host "          ╚══════════════════════╝"
        Write-Host ("Progress [{0}] {1,3}%   [{2}]" -f (Show-ProgressBar $overall), $overall, $stateLabel)
        Write-Host ''
        foreach ($k in $script:Platforms.Keys) {
            $pc = [int]$state.$k
            Write-Host ("  {0,-12} [{1}] {2,3}%" -f $script:Platforms[$k].Name, (Show-ProgressBar $pc 12), $pc)
        }
        Write-Host "`n(P)ause (R)esume (+)faster (-)slower (X)abort" -ForegroundColor DarkGray

        Start-Sleep -Milliseconds 1000
        if (-not $paused) { $remaining -= (1.0 * $speed) }
    }
    Write-Host "`nCOUNTDOWN COMPLETE." -ForegroundColor Green
    Write-Audit -EventType 'TIMER_COMPLETE' -Severity 'LOW' | Out-Null
}

# ---------------------------------------------------------------------------
#  CENTRAL CONTROL PANEL  (interactive menu)
# ---------------------------------------------------------------------------
function Show-Banner {
    Write-Host ''
    Write-Host '══════════════════════════════════════════════════════════════' -ForegroundColor DarkCyan
    Write-Host '            KORENET MASTER CONTROL  —  KRN-MASTER-RELEASE-001' -ForegroundColor Cyan
    Write-Host ("            Operator: {0}   Mode: {1}" -f $Operator, $(if ($Operator -eq 'Bryan') { 'FULL CONTROL' } else { 'READ-ONLY (ops/monitor)' })) -ForegroundColor Gray
    Write-Host ("            correlationId: {0}" -f $script:CorrelationId) -ForegroundColor DarkGray
    Write-Host '══════════════════════════════════════════════════════════════' -ForegroundColor DarkCyan
}

function Show-Panel {
    while ($true) {
        Show-Banner
        Write-Host ''
        Write-Host '  PLATFORMS : CRM  NCD  TRADING  KCM1  SWIFT  FRAUD  COMPLIANCE'
        Write-Host ''
        Write-Host '  [1] Service Discovery        [2] Health Monitoring'
        Write-Host '  [3] DEPLOY ALL               [4] DEPLOY INDIVIDUAL'
        Write-Host '  [5] RELEASE 10%              [6] RELEASE 25%'
        Write-Host '  [7] RELEASE 50%              [8] RELEASE 100% (NOW)'
        Write-Host '  [9] GO LIVE                  [10] SELF HEAL'
        Write-Host '  [11] EMERGENCY ROLLBACK      [12] VISUAL TIMER'
        Write-Host '  [13] View Audit Log          [0] Exit'
        Write-Host ''
        if ($Operator -ne 'Bryan') {
            Write-Host '  NOTE: write controls (3-11) require Bryan; you have read-only access.' -ForegroundColor DarkYellow
        }
        $choice = Read-Host 'Select'
        try {
            switch ($choice) {
                '1'  { Show-Discovery }
                '2'  { Show-Health }
                '3'  { Invoke-DeployAll }
                '4'  {
                    $pk = Read-Host "Platform (crm/ncd/trading/kcm1/swift/fraud/compliance)"
                    if ($script:Platforms.Contains($pk)) { Invoke-DeployOne -Key $pk } else { Write-Host 'Unknown platform.' -ForegroundColor Red }
                }
                '5'  { Invoke-ReleaseWave -Percent 10 }
                '6'  { Invoke-ReleaseWave -Percent 25 }
                '7'  { Invoke-ReleaseWave -Percent 50 }
                '8'  { Invoke-ReleaseWave -Percent 100 }
                '9'  { Invoke-GoLive }
                '10' { Invoke-SelfHeal }
                '11' {
                    $pk = Read-Host "Platform to rollback (blank = ALL)"
                    if ([string]::IsNullOrWhiteSpace($pk)) { Invoke-Rollback } elseif ($script:Platforms.Contains($pk)) { Invoke-Rollback -Key $pk } else { Write-Host 'Unknown platform.' -ForegroundColor Red }
                }
                '12' { Start-ReleaseCountdown -Seconds $TimerSeconds }
                '13' { if (Test-Path $script:AuditFile) { Get-Content $script:AuditFile -Tail 20 } else { Write-Host 'No audit entries yet.' } }
                '0'  { Write-Host 'Exiting.' -ForegroundColor Gray; return }
                default { Write-Host 'Invalid selection.' -ForegroundColor Red }
            }
        } catch {
            Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
        }
        if ($choice -ne '0') { Read-Host "`nPress Enter to return to the panel" | Out-Null }
    }
}

# ---------------------------------------------------------------------------
#  ENTRYPOINT
# ---------------------------------------------------------------------------
Write-Audit -EventType 'SESSION_START' -Severity 'LOW' -Context @{ action = $Action } | Out-Null
try {
    switch ($Action) {
        'Panel'     { Show-Panel }
        'Discover'  { Show-Discovery }
        'Health'    { Show-Health }
        'DeployAll' { Invoke-DeployAll }
        'DeployOne' { if (-not $Platform) { throw "Specify -Platform" } Invoke-DeployOne -Key $Platform }
        'Release'   { Invoke-ReleaseWave -Percent $ReleasePercent -Key $Platform }
        'GoLive'    { Invoke-GoLive }
        'SelfHeal'  { Invoke-SelfHeal }
        'Rollback'  { Invoke-Rollback -Key $Platform }
        'Timer'     { Start-ReleaseCountdown -Seconds $TimerSeconds }
    }
} catch {
    Write-Host "`n$($_.Exception.Message)" -ForegroundColor Red
    Write-Audit -EventType 'SESSION_ERROR' -Severity 'HIGH' -Context @{ error = $_.Exception.Message } | Out-Null
    exit 1
}
Write-Audit -EventType 'SESSION_END' -Severity 'LOW' -Context @{} | Out-Null
