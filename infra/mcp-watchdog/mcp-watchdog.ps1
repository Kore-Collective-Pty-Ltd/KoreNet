#!/usr/bin/env powershell
<#
.SYNOPSIS
    KoreNet MCP Server Watchdog - monitors all persistent HTTP MCP servers and auto-restarts crashed ones.

.DESCRIPTION
    Polls each KoreNet HTTP-based MCP server on a configurable interval. If a server fails its health check, the watchdog:
      1. Logs a structured JSON error event
      2. Attempts to restart the server using its configured restart strategy
      3. Publishes a critical alert to the configured EventBus topic
      4. Tracks consecutive failures and escalates severity after threshold

    stdio-based MCPs are spawned on-demand by VS Code and do NOT require watchdog coverage.

.PARAMETER ConfigPath
    Path to mcp-servers.json. Defaults to the directory containing this script.

.PARAMETER Once
    Run a single health check pass and exit.

.PARAMETER DryRun
    Log what would happen but do not restart servers or publish events.

.EXAMPLE
    .\mcp-watchdog.ps1

.EXAMPLE
    .\mcp-watchdog.ps1 -Once -DryRun

.NOTES
    Security: No secrets are stored in this script. EventBus calls use the configured endpoint.
    The watchdog never reads or writes payment, settlement, or ledger state.
    All restart operations are limited to MCP infrastructure processes.
#>

[CmdletBinding()]
param(
    [string]$ConfigPath = "",
    [switch]$Once,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

# Single-instance guard: duplicate watchdog processes double-poll, double-log and
# double-restart the same servers. The mutex is released automatically on exit.
$script:instanceMutex = New-Object System.Threading.Mutex($false, "Global\KoreNetMcpWatchdog")
if (-not $script:instanceMutex.WaitOne(0)) {
    Write-Host "Another mcp-watchdog instance is already running; exiting." -ForegroundColor Yellow
    return
}

$scriptDir = $PSScriptRoot
if (-not $scriptDir) { $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition }
if (-not $scriptDir) { $scriptDir = $pwd.Path }
$script:ScriptDir = $scriptDir
# Repo root is two levels up from infra/mcp-watchdog. Used to auto-repair stale
# workingDirectory / logPath entries that reference a prior checkout location so
# auto-heal keeps working even if the repo is moved or renamed.
$script:RepoRoot = (Resolve-Path (Join-Path $scriptDir "..\..")).Path

if (-not $ConfigPath) {
    $ConfigPath = Join-Path $scriptDir "mcp-servers.json"
}

function Resolve-WorkingDirectory {
    param([string]$Configured)
    if ($Configured -and (Test-Path $Configured)) { return $Configured }
    return $script:RepoRoot
}

# --- Helpers -------------------------------------------------------------------

function New-CorrelationId {
    return [System.Guid]::NewGuid().ToString("N").Substring(0, 12).ToUpper()
}

function Get-Timestamp {
    return [System.DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
}

function Write-StructuredLog {
    param(
        [string]$CorrelationId,
        [string]$Severity,
        [string]$Source,
        [string]$ErrorCode,
        [string]$Message,
        [hashtable]$Context = @{},
        [string]$LogPath
    )

    $entry = [ordered]@{
        correlationId = $CorrelationId
        severity      = $Severity
        timestamp     = Get-Timestamp
        source        = $Source
        error         = [ordered]@{
            code     = $ErrorCode
            message  = $Message
            category = "infrastructure"
        }
        context = $Context
    }

    $json = $entry | ConvertTo-Json -Depth 5 -Compress

    $color = switch ($Severity) {
        "CRITICAL" { "Red" }
        "HIGH"     { "Yellow" }
        "MEDIUM"   { "Cyan" }
        "LOW"      { "Gray" }
        default    { "White" }
    }
    Write-Host "[$Severity] $(Get-Timestamp) | $Source | $ErrorCode | $Message" -ForegroundColor $color

    if ($LogPath -and (Test-Path (Split-Path $LogPath -Parent))) {
        $logFile = Join-Path $LogPath "mcp-watchdog-$(Get-Date -Format 'yyyyMMdd').jsonl"
        Add-Content -Path $logFile -Value $json -Encoding UTF8
    }

    return $json
}

function Test-McpHealth {
    param(
        [string]$Name,
        [string]$HealthUrl,
        [string]$McpUrl,
        [int]$TimeoutSeconds
    )

    foreach ($url in @($HealthUrl, $McpUrl)) {
        if (-not $url) { continue }
        try {
            $request = [System.Net.WebRequest]::Create($url)
            $request.Method = "GET"
            $request.Timeout = $TimeoutSeconds * 1000
            $response = $request.GetResponse()
            $status = [int]$response.StatusCode
            $response.Close()
            if ($status -ge 200 -and $status -lt 500) {
                return @{ Healthy = $true; StatusCode = $status; Url = $url }
            }
        }
        catch {
            $webResp = $null
            if ($_.Exception -and ($_.Exception | Get-Member -Name Response -MemberType Property -ErrorAction SilentlyContinue)) {
                $webResp = $_.Exception.Response
            }
            if ($webResp -and $webResp.StatusCode) {
                $status = [int]$webResp.StatusCode
                if ($status -ge 200 -and $status -lt 500) {
                    return @{ Healthy = $true; StatusCode = $status; Url = $url }
                }
            }
        }
    }

    return @{ Healthy = $false; StatusCode = 0; Url = $HealthUrl }
}

function Invoke-McpRestart {
    param(
        [pscustomobject]$Server,
        [string]$CorrelationId,
        [bool]$DryRun
    )

    $strategy = $Server.restartStrategy
    $command   = $Server.restartCommand
    $args_     = $Server.restartArgs
    $name      = $Server.name

    # Detach restarted processes from this watchdog's console by redirecting
    # their output to log files. Without redirection a -NoNewWindow child shares
    # the console and is terminated when the watchdog process exits/restarts —
    # which would defeat self-healing across watchdog restarts.
    $wdLogDir = Join-Path $PSScriptRoot "logs"
    if (-not (Test-Path $wdLogDir)) { New-Item -ItemType Directory -Path $wdLogDir -Force | Out-Null }
    $outLog = Join-Path $wdLogDir "$name.out.log"
    $errLog = Join-Path $wdLogDir "$name.err.log"

    Write-Host "  -> Attempting restart of '$name' using strategy: $strategy" -ForegroundColor Cyan

    if ($DryRun) {
        Write-Host "  [DryRun] Would execute: $command $($args_ -join ' ')" -ForegroundColor DarkGray
        return @{ Success = $true; Method = "dry-run"; Output = "DryRun - no action taken" }
    }

    if ($strategy -eq "docker") {
        if ($null -eq $script:dockerAvailable) {
            $script:dockerAvailable = [bool](Get-Command docker -ErrorAction SilentlyContinue)
        }
        if (-not $script:dockerAvailable) {
            Write-Host "  FAIL Docker CLI unavailable for '$name' - trying fallback" -ForegroundColor Yellow
        } else {
        try {
            $proc = Start-Process -FilePath $command -ArgumentList $args_ -Wait -PassThru -NoNewWindow
            if ($proc.ExitCode -eq 0) {
                Write-Host "  OK Docker restart succeeded for '$name'" -ForegroundColor Green
                return @{ Success = $true; Method = "docker"; Output = "exit code 0" }
            }
            Write-Host "  FAIL Docker restart failed (exit $($proc.ExitCode)), trying fallback" -ForegroundColor Yellow
        }
        catch {
            Write-Host "  FAIL Docker restart error: $_  - trying fallback" -ForegroundColor Yellow
        }
        }
    }
    elseif ($command) {
        try {
            $workDir = Resolve-WorkingDirectory -Configured $Server.workingDirectory
            if ($workDir) {
                $proc = Start-Process -FilePath $command -ArgumentList $args_ -WorkingDirectory $workDir -PassThru -NoNewWindow -RedirectStandardOutput $outLog -RedirectStandardError $errLog
            }
            else {
                $proc = Start-Process -FilePath $command -ArgumentList $args_ -PassThru -NoNewWindow -RedirectStandardOutput $outLog -RedirectStandardError $errLog
            }

            Start-Sleep -Seconds 3

            if (-not $proc.HasExited) {
                Write-Host "  OK Primary process started for '$name' (PID: $($proc.Id))" -ForegroundColor Green
                return @{ Success = $true; Method = "$strategy"; Output = "PID $($proc.Id)" }
            }

            Write-Host "  FAIL Primary process exited immediately (code $($proc.ExitCode)), trying fallback" -ForegroundColor Yellow
        }
        catch {
            Write-Host "  FAIL Primary restart error: $_  - trying fallback" -ForegroundColor Yellow
        }
    }

    $hasFallback = ($Server.PSObject.Properties.Name -contains 'fallbackRestartCommand') -and [bool]$Server.fallbackRestartCommand
    if ($hasFallback) {
        try {
            $fallbackCmd  = $Server.fallbackRestartCommand
            $fallbackArgs = $Server.fallbackRestartArgs
            $workDir      = Resolve-WorkingDirectory -Configured $Server.workingDirectory

            Write-Host "  -> Fallback: $fallbackCmd $($fallbackArgs -join ' ')" -ForegroundColor Cyan

            $proc = Start-Process -FilePath $fallbackCmd -ArgumentList $fallbackArgs -WorkingDirectory $workDir -PassThru -NoNewWindow -RedirectStandardOutput $outLog -RedirectStandardError $errLog
            Start-Sleep -Seconds 3

            if (-not $proc.HasExited) {
                Write-Host "  OK Fallback process started for '$name' (PID: $($proc.Id))" -ForegroundColor Green
                return @{ Success = $true; Method = "fallback-cli"; Output = "PID $($proc.Id)" }
            }
            Write-Host "  FAIL Fallback process exited immediately (code $($proc.ExitCode))" -ForegroundColor Red
            return @{ Success = $false; Method = "fallback-cli"; Output = "exited immediately" }
        }
        catch {
            Write-Host "  FAIL Fallback restart error: $_" -ForegroundColor Red
            return @{ Success = $false; Method = "fallback-cli"; Output = "$_" }
        }
    }

    return @{ Success = $false; Method = "none"; Output = "No restart strategy available" }
}

# --- EventBus auth: resolve the publish JWT from Key Vault (no hardcoded secret) --
# Precedence: explicit $env:KORENET_MCP_JWT wins; otherwise fetch the established
# Bearer token from Key Vault via the operator's az login (DefaultAzureCredential),
# vault/secret overridable by env. Cached for the process; fail-soft (returns $null
# so publish degrades to unauthenticated exactly as before — never crashes the loop).
# The secret VALUE is never written to logs or the console.
$script:__mcpJwtCache = $null
$script:__mcpJwtTried = $false
$script:dockerAvailable = $null
function Resolve-KoreNetMcpJwt {
    if ($env:KORENET_MCP_JWT) { return $env:KORENET_MCP_JWT }
    if ($script:__mcpJwtCache) { return $script:__mcpJwtCache }
    if ($script:__mcpJwtTried) { return $null }
    $script:__mcpJwtTried = $true
    $vault  = if ($env:KORENET_MCP_JWT_VAULT) { $env:KORENET_MCP_JWT_VAULT } else { 'koreconfigsa' }
    $secret = if ($env:KORENET_MCP_JWT_SECRET) { $env:KORENET_MCP_JWT_SECRET } else { 'JWT-API-KEY' }
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) { return $null }
    try {
        $val = az keyvault secret show --vault-name $vault --name $secret --query value -o tsv 2>$null
        if ($LASTEXITCODE -eq 0 -and $val) {
            $script:__mcpJwtCache = ($val -join '').Trim()
            Write-Host "  OK Resolved EventBus JWT from Key Vault ($vault/$secret)" -ForegroundColor DarkGreen
            return $script:__mcpJwtCache
        }
    } catch { }
    return $null
}

function Test-GovernanceIntegrity {
    <#
        Guards the governance content of AGENTS.md and the .github/agents sub-files.
        External rewrites have repeatedly stripped tool grants (including the PNR /
        GO-LIVE arming servers) and removed embedded governance. Detection only -
        the watchdog never edits authority files, it raises the alarm.
    #>
    param(
        [Parameter(Mandatory)] $Guard,
        [Parameter(Mandatory)] [string]$RepoRoot
    )

    $result = [ordered]@{ Healthy = $true; Message = ''; Detail = '' }

    $sourceOfRecord = Join-Path $RepoRoot ([string]$Guard.governanceSourceOfRecord)
    if (-not (Test-Path $sourceOfRecord)) {
        $result.Healthy = $false
        $result.Message = "governance source of record is missing: $($Guard.governanceSourceOfRecord)"
        return [pscustomobject]$result
    }

    $guarded = Join-Path $RepoRoot ([string]$Guard.guardedPath)
    if (-not (Test-Path $guarded)) {
        $result.Healthy = $false
        $result.Message = "guarded path is missing: $($Guard.guardedPath)"
        return [pscustomobject]$result
    }

    $validatorCommand = [string]$Guard.validatorCommand
    if (-not (Get-Command $validatorCommand -ErrorAction SilentlyContinue)) {
        $result.Healthy = $false
        $result.Message = "validator command not found: $validatorCommand"
        return [pscustomobject]$result
    }

    # validatorArgs are repo-relative (e.g. Scripts/validate_agent_manifests.py)
    # and the validator resolves paths from its cwd, so resolve args against the
    # repo root and run the check there - the watchdog is often launched from
    # C:\Windows\System32 where relative paths silently produce a false alarm.
    $validatorArgs = @($Guard.validatorArgs | ForEach-Object {
        $arg = [string]$_
        if (-not [System.IO.Path]::IsPathRooted($arg) -and (Test-Path (Join-Path $RepoRoot $arg))) {
            (Resolve-Path (Join-Path $RepoRoot $arg)).Path
        } else { $arg }
    })

    Push-Location $RepoRoot
    try { $output = & $validatorCommand @validatorArgs 2>&1 }
    finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) {
        $result.Healthy = $false
        $result.Message = "agent governance validation failed (exit $LASTEXITCODE)"
        $result.Detail  = ($output | Out-String).Trim()
    }

    return [pscustomobject]$result
}

function Publish-ErrorEvent {
    param(
        [string]$Endpoint,
        [string]$CorrelationId,
        [string]$Severity,
        [string]$Topic,
        [string]$ErrorCode,
        [string]$Message,
        [hashtable]$Context,
        [bool]$DryRun
    )

    if (-not $Endpoint) { return }

    if ($Endpoint -match '(?i)^file://') {
        Write-Host "  WARN Refusing EventBus publish: file:// endpoint is not allowed ($Endpoint)" -ForegroundColor DarkYellow
        return
    }
    if ($Endpoint -notmatch '^https://') {
        Write-Host "  WARN Refusing EventBus publish: endpoint must use https:// ($Endpoint)" -ForegroundColor DarkYellow
        return
    }

    $payload = @{
        correlationId = $CorrelationId
        severity      = $Severity
        topic         = $Topic
        source        = "mcp-watchdog"
        timestamp     = Get-Timestamp
        error         = @{
            code     = $ErrorCode
            message  = $Message
            category = "infrastructure"
        }
        context = $Context
    } | ConvertTo-Json -Depth 5

    if ($DryRun) {
        Write-Host "  [DryRun] Would publish to EventBus: $Endpoint" -ForegroundColor DarkGray
        return
    }

    try {
        $headers = @{}
        $jwt = Resolve-KoreNetMcpJwt
        if ($jwt) {
            $headers['Authorization'] = "Bearer $jwt"
        }

        Invoke-RestMethod -Uri $Endpoint -Method POST -Body $payload -ContentType "application/json" -Headers $headers -TimeoutSec 10 -ErrorAction Stop | Out-Null
        Write-Host "  OK Error event published to $Topic" -ForegroundColor DarkGreen
    }
    catch {
        if ($_.Exception.Message -match '401') {
            Write-Host "  WARN EventBus publish unauthorized at $Endpoint (no JWT: set KORENET_MCP_JWT or ensure az login can read Key Vault koreconfigsa/JWT-API-KEY)" -ForegroundColor DarkYellow
        }
        else {
            Write-Host "  WARN Could not publish to EventBus ($Endpoint): $_" -ForegroundColor DarkYellow
        }
    }
}

# --- Load configuration --------------------------------------------------------

if (-not (Test-Path $ConfigPath)) {
    Write-Error "Config not found: $ConfigPath"
    exit 1
}

$config  = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$wdCfg   = $config.watchdog
$servers = $config.servers

# --- Path portability ----------------------------------------------------------
# The watchdog must self-heal THIS clone regardless of any absolute path baked
# into the config (the repo may live at a different location than when the
# config was authored, and multiple clones may coexist). Resolve the repo root
# and log path from the watchdog's own location and override stale config values.
$scriptRoot = $PSScriptRoot
if (-not $scriptRoot) { $scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition }
$repoRoot = (Resolve-Path (Join-Path $scriptRoot "..\..")).Path

$logPath = Join-Path $scriptRoot "logs"
if (-not (Test-Path $logPath)) {
    New-Item -ItemType Directory -Path $logPath -Force | Out-Null
}

# Normalise each server's workingDirectory: relative entries resolve against the
# resolved repo root, and absolute entries pointing at a DIFFERENT clone (e.g.
# the config was authored on C:\Code\korenetnew while multiple clones coexist)
# are stale — substitute the resolved repo root so fallback restarts always
# spawn the local server scripts from THIS clone.
foreach ($srv in $servers) {
    $wd = $null
    if ($srv.PSObject.Properties.Name -contains 'workingDirectory') { $wd = $srv.workingDirectory }
    $resolvedWd = $null
    if ($wd) {
        $resolvedWd = if ([System.IO.Path]::IsPathRooted($wd)) {
            try { (Resolve-Path $wd -ErrorAction Stop).Path } catch { $null }
        } else {
            try { (Resolve-Path (Join-Path $repoRoot $wd) -ErrorAction Stop).Path } catch { $null }
        }
    }
    $staleClone = $resolvedWd -and ($resolvedWd -ne $repoRoot) -and
        (Test-Path (Join-Path $resolvedWd 'infra\mcp-watchdog'))
    if (-not $resolvedWd -or $staleClone) {
        if ($wd -and $resolvedWd) {
            Write-Host "  WARN stale workingDirectory '$wd' for '$($srv.name)' - re-anchored to $repoRoot" -ForegroundColor Yellow
        }
        if ($srv.PSObject.Properties.Name -contains 'workingDirectory') {
            $srv.workingDirectory = $repoRoot
        }
        else {
            $srv | Add-Member -NotePropertyName workingDirectory -NotePropertyValue $repoRoot -Force
        }
    }
}

$failureCount = @{}
foreach ($srv in $servers) { $failureCount[$srv.name] = 0 }

Write-Host ""
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "  KoreNet MCP Watchdog - started $(Get-Timestamp)" -ForegroundColor Cyan
Write-Host "  Config  : $ConfigPath" -ForegroundColor DarkGray
Write-Host "  Servers : $($servers.Count)" -ForegroundColor DarkGray
Write-Host "  Interval: $($wdCfg.pollIntervalSeconds)s | Timeout: $($wdCfg.healthTimeoutSeconds)s | DryRun: $DryRun" -ForegroundColor DarkGray
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host ""

# --- Main watchdog loop --------------------------------------------------------

$pollNumber = 0   # governance guard runs on poll 0, then every N polls

do {
    $correlationId = New-CorrelationId
    Write-Host "--- Poll $correlationId @ $(Get-Timestamp)" -ForegroundColor DarkGray

    foreach ($server in $servers) {
        $name      = $server.name
        $healthUrl = $server.healthUrl
        $mcpUrl    = $server.mcpUrl
        $timeout   = [int]$wdCfg.healthTimeoutSeconds
        $severity  = $server.severity
        $errorCode = $server.errorCode
        $topic     = $server.errorTopic

        # A server is locally managed only when its health/mcp endpoint is on this
        # host. Cluster-hosted servers (e.g. https://mcp-*.korenet.cloud) are
        # auto-healed by Kubernetes (Deployment restart + liveness/readiness
        # probes); the watchdog observes and alerts on them but must NOT attempt a
        # futile local restart (there is no local process / npm package to spawn).
        $isLocal = ($healthUrl -match '127\.0\.0\.1|localhost') -or ($mcpUrl -match '127\.0\.0\.1|localhost')

        $result = Test-McpHealth -Name $name -HealthUrl $healthUrl -McpUrl $mcpUrl -TimeoutSeconds $timeout

        if ($result.Healthy) {
            if ($failureCount[$name] -gt 0) {
                Write-Host "  OK $name recovered (HTTP $($result.StatusCode))" -ForegroundColor Green
                $failureCount[$name] = 0
            }
            else {
                Write-Host "  OK $name OK (HTTP $($result.StatusCode))" -ForegroundColor DarkGreen
            }
            continue
        }

        $failureCount[$name]++
        $attempt = $failureCount[$name]

        $context = @{
            name           = $name
            port           = [int]$server.port
            healthUrl      = $healthUrl
            consecutiveFails = $attempt
            maxAttempts    = [int]$wdCfg.maxRestartAttempts
            description    = $server.description
        }

        $logJson = Write-StructuredLog `
            -CorrelationId $correlationId `
            -Severity $severity `
            -Source "mcp-watchdog" `
            -ErrorCode $errorCode `
            -Message "$name is unreachable on port $($server.port) (attempt $attempt)" `
            -Context $context `
            -LogPath $logPath

        if ($wdCfg.publishToEventBus -and $name -ne "eventbus-mcp") {
            Publish-ErrorEvent `
                -Endpoint $wdCfg.eventBusEndpoint `
                -CorrelationId $correlationId `
                -Severity $severity `
                -Topic $topic `
                -ErrorCode $errorCode `
                -Message "$name is unreachable on port $($server.port) (attempt $attempt)" `
                -Context $context `
                -DryRun ([bool]$DryRun)
        }
        elseif ($name -eq "eventbus-mcp") {
            Write-Host "  WARN eventbus-mcp is down - EventBus publish skipped to avoid recursion" -ForegroundColor DarkYellow
        }

        if (-not $isLocal) {
            Write-Host "  INFO $name is cluster-managed (remote endpoint); Kubernetes handles autoheal - watchdog observing only" -ForegroundColor DarkCyan
        }
        elseif ($attempt -le [int]$wdCfg.maxRestartAttempts) {
            $restartResult = Invoke-McpRestart -Server $server -CorrelationId $correlationId -DryRun ([bool]$DryRun)

            if ($restartResult.Success) {
                if (-not $DryRun) { Start-Sleep -Seconds 5 }
                $verify = Test-McpHealth -Name $name -HealthUrl $healthUrl -McpUrl $mcpUrl -TimeoutSeconds $timeout
                if ($verify.Healthy) {
                    Write-Host "  OK $name is healthy after restart" -ForegroundColor Green
                    $failureCount[$name] = 0
                }
                else {
                    Write-Host "  FAIL $name still down after restart" -ForegroundColor Red
                }
            }
        }
        elseif ($attempt -gt [int]$wdCfg.maxRestartAttempts) {
            Write-Host "  FAIL $name exceeded max restart attempts ($([int]$wdCfg.maxRestartAttempts)) - escalating to CRITICAL" -ForegroundColor Red

            Write-StructuredLog `
                -CorrelationId $correlationId `
                -Severity "CRITICAL" `
                -Source "mcp-watchdog" `
                -ErrorCode "${errorCode}_ESCALATED" `
                -Message "$name has failed $attempt consecutive health checks and exceeded restart threshold. Manual intervention required." `
                -Context $context `
                -LogPath $logPath | Out-Null

            Publish-ErrorEvent `
                -Endpoint $wdCfg.eventBusEndpoint `
                -CorrelationId $correlationId `
                -Severity "CRITICAL" `
                -Topic $topic `
                -ErrorCode "${errorCode}_ESCALATED" `
                -Message "${name}: $attempt consecutive failures, restart threshold exceeded - manual intervention required" `
                -Context $context `
                -DryRun ([bool]$DryRun)
        }
    }

    # --- Governance guard ------------------------------------------------------
    # Beyond local MCP processes, the watchdog guards the governance content of
    # AGENTS.md and its .github/agents sub-files against external rewrites.
    $guard = $null
    if ($wdCfg.PSObject.Properties.Name -contains 'governanceGuard') { $guard = $wdCfg.governanceGuard }
    if ($guard -and [bool]$guard.enabled) {
        $everyN = if ($guard.everyNPolls) { [int]$guard.everyNPolls } else { 10 }
        if (($pollNumber % $everyN) -eq 0) {
            $gov = Test-GovernanceIntegrity -Guard $guard -RepoRoot $repoRoot
            if ($gov.Healthy) {
                Write-Host "  OK governance intact (AGENTS.md + $($guard.guardedPath))" -ForegroundColor DarkGreen
            }
            else {
                Write-Host "  FAIL GOVERNANCE DRIFT: $($gov.Message)" -ForegroundColor Red
                if ($gov.Detail) { Write-Host $gov.Detail -ForegroundColor DarkRed }
                Write-StructuredLog `
                    -CorrelationId $correlationId `
                    -Severity ([string]$guard.severity) `
                    -Source "mcp-watchdog" `
                    -ErrorCode ([string]$guard.errorCode) `
                    -Message $gov.Message `
                    -Context @{ detail = [string]$gov.Detail; guardedPath = [string]$guard.guardedPath } `
                    -LogPath $logPath | Out-Null
                Publish-ErrorEvent `
                    -Endpoint $wdCfg.eventBusEndpoint `
                    -CorrelationId $correlationId `
                    -Severity ([string]$guard.severity) `
                    -Topic ([string]$guard.errorTopic) `
                    -ErrorCode ([string]$guard.errorCode) `
                    -Message "Agent governance drift detected: $($gov.Message)" `
                    -Context @{ detail = [string]$gov.Detail; guardedPath = [string]$guard.guardedPath } `
                    -DryRun ([bool]$DryRun)
            }
        }
    }

    Write-Host ""

    if ($Once) { break }

    Start-Sleep -Seconds ([int]$wdCfg.pollIntervalSeconds)
    $pollNumber++

} while ($true)

Write-Host "KoreNet MCP Watchdog stopped @ $(Get-Timestamp)" -ForegroundColor DarkGray
