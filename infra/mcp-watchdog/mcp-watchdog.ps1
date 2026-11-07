#!/usr/bin/env powershell
<#
.SYNOPSIS
    Monitor MCP health and restart locally managed servers within a bounded budget.

.DESCRIPTION
    Polls each KoreNet HTTP-based MCP server on a configurable interval. If a server fails its health check, the watchdog:
      1. Logs a structured JSON error event
      2. Publishes the error and notifies Teams when configured
      3. Rechecks health and restarts locally managed servers within the configured budget
      4. Escalates once when the restart budget is exhausted

    stdio-based MCPs are spawned on-demand by VS Code and do NOT require watchdog coverage.

.PARAMETER ConfigPath
    Path to mcp-servers.json. Defaults to the directory containing this script.

.PARAMETER Once
    Run a single health check pass and exit.

.PARAMETER DryRun
    Log what would happen but do not restart servers or publish events.

.PARAMETER ObserveIntegration
    Check endpoints from the integration manifest without restarting them.

.PARAMETER IntegrationConfigPath
    Override the integration manifest used with ObserveIntegration.

.PARAMETER PollIntervalSeconds
    Override the configured polling interval.

.PARAMETER MaxRestartAttempts
    Override the configured restart budget.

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
    [switch]$DryRun,
    [switch]$ObserveIntegration,
    [string]$IntegrationConfigPath = "",
    [int]$PollIntervalSeconds = 0,
    [int]$MaxRestartAttempts = -1
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

# Single-instance guard: duplicate watchdog processes double-poll, double-log and
# double-restart the same servers. Release the mutex when this invocation ends.
$mutexName = if ($ObserveIntegration) { "Global\KoreNetMcpIntegrationHealth" } else { "Global\KoreNetMcpWatchdog" }
if ($Once -and $DryRun) { $mutexName += "-Diagnostic" }
$script:instanceMutex = New-Object System.Threading.Mutex($false, $mutexName)
try {
    $instanceAcquired = $script:instanceMutex.WaitOne(0)
}
catch [System.Threading.AbandonedMutexException] {
    $script:instanceMutex.ReleaseMutex()
    $script:instanceMutex.Dispose()
    Write-Error "A previous watchdog instance abandoned its lock; review it before retrying."
    exit 1
}
if (-not $instanceAcquired) {
    $script:instanceMutex.Dispose()
    Write-Host "Another mcp-watchdog instance is already running; no health check was performed." -ForegroundColor Red
    exit 1
}

try {
$scriptDir = $PSScriptRoot
if (-not $scriptDir) { $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition }
if (-not $scriptDir) { $scriptDir = $pwd.Path }
$script:ScriptDir = $scriptDir
# Repo root is two levels up from infra/mcp-watchdog. Used to auto-repair stale
# workingDirectory / logPath entries that reference a prior checkout location so
# auto-heal keeps working even if the repo is moved or renamed.
$script:RepoRoot = (Resolve-Path (Join-Path $scriptDir "..\..")).Path
. (Join-Path $scriptDir "mcp-health.ps1")
. (Join-Path $scriptDir "mcp-notifications.ps1")

if (-not $ConfigPath) {
    $ConfigPath = Join-Path $scriptDir "mcp-servers.json"
}

function Resolve-WorkingDirectory {
    param([string]$Configured)
    if ($Configured -and (Test-Path $Configured)) { return $Configured }
    return $script:RepoRoot
}

function Invoke-McpRestart {
    param(
        [pscustomobject]$Server,
        [string]$CorrelationId,
        [bool]$DryRun
    )

    $strategy = if ("restartStrategy" -in $Server.PSObject.Properties.Name) { [string]$Server.restartStrategy } else { "" }
    $command = if ("restartCommand" -in $Server.PSObject.Properties.Name) { [string]$Server.restartCommand } else { "" }
    $args_ = @(if ("restartArgs" -in $Server.PSObject.Properties.Name) { $Server.restartArgs })
    $name      = $Server.name

    if ($strategy -eq "docker") {
        if ($command -notin @("docker", "docker.exe") -or $args_.Count -ne 2 -or
            $args_[0] -ne "restart" -or $args_[1] -ne $name) {
            return @{ Success = $false; Method = "docker"; Output = "invalid Docker restart mapping"; NonRetryable = $true }
        }
    }
    elseif ($strategy -eq "local-process") {
        if ($command -notin @("node", "node.exe") -or $args_.Count -eq 0 -or
            [string]$args_[0] -notmatch '\.js$') {
            return @{ Success = $false; Method = "local-process"; Output = "invalid Node restart mapping"; NonRetryable = $true }
        }
    }
    else {
        return @{ Success = $false; Method = "none"; Output = "unsupported restart strategy"; NonRetryable = $true }
    }

    $hasFallback = ($Server.PSObject.Properties.Name -contains "fallbackRestartCommand") -and [bool]$Server.fallbackRestartCommand
    if ($hasFallback) {
        $fallbackArgs = @(if ("fallbackRestartArgs" -in $Server.PSObject.Properties.Name) { $Server.fallbackRestartArgs })
        if ($Server.fallbackRestartCommand -notin @("node", "node.exe") -or
            $fallbackArgs.Count -eq 0 -or [string]$fallbackArgs[0] -notmatch '\.js$') {
            return @{ Success = $false; Method = "fallback-cli"; Output = "invalid Node fallback mapping"; NonRetryable = $true }
        }
    }

    # Detach restarted processes from this watchdog's console by redirecting
    # their output to log files. Without redirection a -NoNewWindow child shares
    # the console and is terminated when the watchdog process exits/restarts —
    # which would defeat self-healing across watchdog restarts.
    Write-Host "  -> Attempting restart of '$name' using strategy: $strategy" -ForegroundColor Cyan

    if ($strategy -eq "local-process" -and $command -in @("node", "node.exe") -and $args_.Count -gt 0) {
        $workDir = Resolve-WorkingDirectory -Configured $Server.workingDirectory
        $scriptPath = [string]$args_[0]
        if (-not [System.IO.Path]::IsPathRooted($scriptPath)) {
            $scriptPath = Join-Path $workDir $scriptPath
        }
        if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) {
            Write-Host "  FAIL Restart script for '$name' is missing: $scriptPath" -ForegroundColor Red
            return @{ Success = $false; Method = "local-process"; Output = "restart script missing"; NonRetryable = $true }
        }
    }

    if ($DryRun) {
        Write-Host "  [DryRun] Would execute: $command $($args_ -join ' ')" -ForegroundColor DarkGray
        return @{ Success = $true; Method = "dry-run"; Output = "DryRun - no action taken" }
    }

    $wdLogDir = Join-Path $PSScriptRoot "logs"
    if (-not (Test-Path $wdLogDir)) { New-Item -ItemType Directory -Path $wdLogDir -Force | Out-Null }
    $outLog = Join-Path $wdLogDir "$name.out.log"
    $errLog = Join-Path $wdLogDir "$name.err.log"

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

# EventBus authentication uses the injected KORENET_MCP_JWT. Previously it fetched the
# Bearer token from Key Vault via the operator's az login (DefaultAzureCredential),
# credential directly; that fallback has been removed.
$script:dockerAvailable = $null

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

# --- Load configuration --------------------------------------------------------

if (-not (Test-Path $ConfigPath)) {
    Write-Error "Config not found: $ConfigPath"
    exit 1
}

$config  = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$wdCfg   = $config.watchdog
$servers = $config.servers

if ($ObserveIntegration) {
    if (-not $IntegrationConfigPath) {
        $IntegrationConfigPath = Join-Path $scriptDir "agent-mcp-integration.json"
    }
    if (-not (Test-Path -LiteralPath $IntegrationConfigPath -PathType Leaf)) {
        throw "Integration config not found: $IntegrationConfigPath"
    }
    $integration = Get-Content -LiteralPath $IntegrationConfigPath -Raw | ConvertFrom-Json
    $servers = @()
    foreach ($entry in $integration.mcpServers.PSObject.Properties) {
        $definition = $entry.Value
        if ("healthEndpoint" -notin $definition.PSObject.Properties.Name -or -not $definition.healthEndpoint) {
            continue
        }
        $mcpUrl = if ("url" -in $definition.PSObject.Properties.Name) { [string]$definition.url } else { "" }
        $uri = $null
        $port = if ([Uri]::TryCreate([string]$definition.healthEndpoint, [UriKind]::Absolute, [ref]$uri)) { $uri.Port } else { 0 }
        $topic = if ("eventBusTopic" -in $wdCfg.PSObject.Properties.Name) { [string]$wdCfg.eventBusTopic } else { "korenet-infrastructure-errors" }
        $servers += [pscustomobject]@{
            name = $entry.Name
            description = "MCP integration endpoint"
            port = $port
            healthUrl = [string]$definition.healthEndpoint
            mcpUrl = $mcpUrl
            severity = "HIGH"
            errorCode = "MCP_INTEGRATION_HEALTH_FAILED"
            errorTopic = $topic
        }
    }
    if ($servers.Count -eq 0) { throw "Integration config contains no health endpoints." }
}

if ($PSBoundParameters.ContainsKey("PollIntervalSeconds")) {
    if ($PollIntervalSeconds -lt 1) { throw "PollIntervalSeconds must be positive." }
    $wdCfg.pollIntervalSeconds = $PollIntervalSeconds
}
if ($PSBoundParameters.ContainsKey("MaxRestartAttempts")) {
    if ($MaxRestartAttempts -lt 0) { throw "MaxRestartAttempts must not be negative." }
    $wdCfg.maxRestartAttempts = $MaxRestartAttempts
}
$cooldownSeconds = if ($wdCfg.PSObject.Properties.Name -contains "restartCooldownSeconds") {
    [int]$wdCfg.restartCooldownSeconds
} else { 0 }
$restartLockTimeoutSeconds = if ($wdCfg.PSObject.Properties.Name -contains "restartLockTimeoutSeconds") {
    [int]$wdCfg.restartLockTimeoutSeconds
} else { 600 }
if ([int]$wdCfg.pollIntervalSeconds -lt 1 -or [int]$wdCfg.healthTimeoutSeconds -lt 1 -or
    [int]$wdCfg.maxRestartAttempts -lt 0 -or $cooldownSeconds -lt 0 -or $restartLockTimeoutSeconds -lt 1) {
    throw "Watchdog polling, timeout, restart limit, cooldown, or startup lock timeout is invalid."
}
$teamsEnabled = ($wdCfg.PSObject.Properties.Name -contains "publishToTeams") -and [bool]$wdCfg.publishToTeams
$teamsEndpoint = if ($wdCfg.PSObject.Properties.Name -contains "teamsEndpoint") { [string]$wdCfg.teamsEndpoint } else { "" }
$teamsChannel = if ($wdCfg.PSObject.Properties.Name -contains "teamsChannel") { [string]$wdCfg.teamsChannel } else { "" }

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
    else {
        $srv.workingDirectory = $resolvedWd
    }
}

$failureCount = @{}
$restartAttempts = @{}
$lastRestartUtc = @{}
$escalated = @{}
$lastBusStatus = @{}
$lockBlockedSinceUtc = @{}
$lockEscalated = @{}
foreach ($srv in $servers) {
    $failureCount[$srv.name] = 0
    $restartAttempts[$srv.name] = 0
    $lastRestartUtc[$srv.name] = [datetime]::MinValue
    $escalated[$srv.name] = $false
    $lastBusStatus[$srv.name] = ""
    $lockBlockedSinceUtc[$srv.name] = [datetime]::MinValue
    $lockEscalated[$srv.name] = $false
}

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
    $governanceHealthy = $true
    Write-Host "--- Poll $correlationId @ $(Get-Timestamp)" -ForegroundColor DarkGray

    foreach ($server in $servers) {
        $name      = $server.name
        $healthUrl = $server.healthUrl
        $mcpUrl    = $server.mcpUrl
        $timeout   = [int]$wdCfg.healthTimeoutSeconds
        $severity  = $server.severity
        $errorCode = $server.errorCode
        $topic     = $server.errorTopic

        $isLocal = -not $ObserveIntegration -and (Test-McpLocalEndpointSet -Urls @($healthUrl, $mcpUrl))

        $result = Test-McpHealth -Name $name -HealthUrl $healthUrl -McpUrl $mcpUrl -TimeoutSeconds $timeout

        if ($result.Healthy) {
            if ($failureCount[$name] -gt 0) {
                Write-Host "  OK $name recovered (HTTP $($result.StatusCode))" -ForegroundColor Green
                $failureCount[$name] = 0
            }
            else {
                Write-Host "  OK $name OK (HTTP $($result.StatusCode))" -ForegroundColor DarkGreen
            }
            $restartAttempts[$name] = 0
            $escalated[$name] = $false
            $lastBusStatus[$name] = ""
            $lockBlockedSinceUtc[$name] = [datetime]::MinValue
            $lockEscalated[$name] = $false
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
            restartAttempts = $restartAttempts[$name]
            healthReason   = $result.Reason
            httpStatus     = $result.StatusCode
            description    = $server.description
        }
        $failureMessage = "$name health check failed ($($result.Reason), HTTP $($result.StatusCode), poll $attempt)"

        Write-StructuredLog `
            -CorrelationId $correlationId `
            -Severity $severity `
            -Source "mcp-watchdog" `
            -ErrorCode $errorCode `
            -Message $failureMessage `
            -Context $context `
            -LogPath $logPath | Out-Null

        $busStatus = "DISABLED"
        if ($wdCfg.publishToEventBus) {
            $busStatus = Publish-ErrorEvent `
                -Endpoint $wdCfg.eventBusEndpoint `
                -CorrelationId $correlationId `
                -Severity $severity `
                -Topic $topic `
                -ErrorCode $errorCode `
                -Message $failureMessage `
                -Context $context `
                -DryRun ([bool]$DryRun)
        }
        if ($teamsEnabled -and ($attempt -eq 1 -or
            ($busStatus -eq "UNCONFIRMED" -and $lastBusStatus[$name] -ne "UNCONFIRMED"))) {
            Send-TeamsAlert -Endpoint $teamsEndpoint -Channel $teamsChannel -CorrelationId $correlationId `
                -Severity $severity -ErrorCode $errorCode -Message $failureMessage `
                -BusStatus $busStatus -DryRun ([bool]$DryRun)
        }
        $lastBusStatus[$name] = $busStatus

        if (-not $isLocal) {
            Write-Host "  INFO $name is observation-only; no local restart will be attempted" -ForegroundColor DarkCyan
        }
        else {
            $decision = Get-McpRestartDecision -Attempts $restartAttempts[$name] `
                -MaxAttempts ([int]$wdCfg.maxRestartAttempts) -LastRestartUtc $lastRestartUtc[$name] `
                -NowUtc ([datetime]::UtcNow) -CooldownSeconds $cooldownSeconds -Escalated $escalated[$name]

            if ($decision -eq "restart") {
                $restartMutex = New-Object System.Threading.Mutex($false, "Global\KoreNetMcpStartup")
                try {
                    $restartLockAcquired = $restartMutex.WaitOne(0)
                }
                catch [System.Threading.AbandonedMutexException] {
                    $restartMutex.ReleaseMutex()
                    $restartMutex.Dispose()
                    Write-StructuredLog -CorrelationId $correlationId -Severity "HIGH" -Source "mcp-watchdog" `
                        -ErrorCode "MCP_STARTUP_MUTEX_ABANDONED" -Message "A previous MCP startup ended while holding its lock" `
                        -Context $context -LogPath $logPath | Out-Null
                    $lockBusStatus = "DISABLED"
                    if ($wdCfg.publishToEventBus) {
                        $lockBusStatus = Publish-ErrorEvent -Endpoint $wdCfg.eventBusEndpoint -CorrelationId $correlationId `
                            -Severity "HIGH" -Topic $topic -ErrorCode "MCP_STARTUP_MUTEX_ABANDONED" `
                            -Message "A previous MCP startup ended while holding its lock" -Context $context -DryRun ([bool]$DryRun)
                    }
                    if ($teamsEnabled) {
                        Send-TeamsAlert -Endpoint $teamsEndpoint -Channel $teamsChannel -CorrelationId $correlationId `
                            -Severity "HIGH" -ErrorCode "MCP_STARTUP_MUTEX_ABANDONED" `
                            -Message "A previous MCP startup ended while holding its lock" `
                            -BusStatus $lockBusStatus -DryRun ([bool]$DryRun)
                    }
                    continue
                }
                if (-not $restartLockAcquired) {
                    $restartMutex.Dispose()
                    Write-Host "  INFO $name restart deferred while MCP startup is in progress" -ForegroundColor DarkCyan
                    $nowUtc = [datetime]::UtcNow
                    if ($lockBlockedSinceUtc[$name] -eq [datetime]::MinValue) {
                        $lockBlockedSinceUtc[$name] = $nowUtc
                    }
                    $blockedSeconds = ($nowUtc - $lockBlockedSinceUtc[$name]).TotalSeconds
                    if (-not $lockEscalated[$name] -and $blockedSeconds -ge $restartLockTimeoutSeconds) {
                        $lockEscalated[$name] = $true
                        $context.lockBlockedSeconds = [int]$blockedSeconds
                        $context.lockTimeoutSeconds = $restartLockTimeoutSeconds
                        $lockMessage = "$name restart is blocked by the MCP startup lock; manual investigation required"
                        Write-StructuredLog -CorrelationId $correlationId -Severity "HIGH" -Source "mcp-watchdog" `
                            -ErrorCode "MCP_STARTUP_LOCK_TIMEOUT" -Message $lockMessage `
                            -Context $context -LogPath $logPath | Out-Null
                        $lockBusStatus = "DISABLED"
                        if ($wdCfg.publishToEventBus) {
                            $lockBusStatus = Publish-ErrorEvent -Endpoint $wdCfg.eventBusEndpoint -CorrelationId $correlationId `
                                -Severity "HIGH" -Topic $topic -ErrorCode "MCP_STARTUP_LOCK_TIMEOUT" `
                                -Message $lockMessage -Context $context -DryRun ([bool]$DryRun)
                        }
                        if ($teamsEnabled) {
                            Send-TeamsAlert -Endpoint $teamsEndpoint -Channel $teamsChannel -CorrelationId $correlationId `
                                -Severity "HIGH" -ErrorCode "MCP_STARTUP_LOCK_TIMEOUT" -Message $lockMessage `
                                -BusStatus $lockBusStatus -DryRun ([bool]$DryRun)
                        }
                    }
                    continue
                }
                $lockBlockedSinceUtc[$name] = [datetime]::MinValue
                $lockEscalated[$name] = $false
                try {
                    $preflight = Test-McpHealth -Name $name -HealthUrl $healthUrl -McpUrl $mcpUrl -TimeoutSeconds $timeout
                    if ($preflight.Healthy) {
                        Write-Host "  OK $name recovered before restart" -ForegroundColor Green
                        $failureCount[$name] = 0
                        $restartAttempts[$name] = 0
                        $escalated[$name] = $false
                        continue
                    }

                    $restartAttempts[$name]++
                    $lastRestartUtc[$name] = [datetime]::UtcNow
                    $context.restartAttempts = $restartAttempts[$name]
                    $restartResult = Invoke-McpRestart -Server $server -CorrelationId $correlationId -DryRun ([bool]$DryRun)

                    if (-not $restartResult.Success) {
                        if ($restartResult.ContainsKey("NonRetryable") -and $restartResult.NonRetryable) {
                            $restartAttempts[$name] = [int]$wdCfg.maxRestartAttempts
                        }
                        $context.restartMethod = [string]$restartResult.Method
                        $context.restartReason = if ($restartResult.ContainsKey("NonRetryable") -and $restartResult.NonRetryable) {
                            "INVALID_RESTART_CONFIGURATION"
                        } else { "PROCESS_START_FAILED" }
                        Write-StructuredLog -CorrelationId $correlationId -Severity "HIGH" -Source "mcp-watchdog" `
                            -ErrorCode "${errorCode}_RESTART_FAILED" -Message "$name restart failed" `
                            -Context $context -LogPath $logPath | Out-Null
                        $restartBusStatus = "DISABLED"
                        if ($wdCfg.publishToEventBus) {
                            $restartBusStatus = Publish-ErrorEvent -Endpoint $wdCfg.eventBusEndpoint -CorrelationId $correlationId `
                                -Severity "HIGH" -Topic $topic -ErrorCode "${errorCode}_RESTART_FAILED" `
                                -Message "$name restart failed" -Context $context -DryRun ([bool]$DryRun)
                        }
                        if ($teamsEnabled) {
                            Send-TeamsAlert -Endpoint $teamsEndpoint -Channel $teamsChannel -CorrelationId $correlationId `
                                -Severity "HIGH" -ErrorCode "${errorCode}_RESTART_FAILED" -Message "$name restart failed" `
                                -BusStatus $restartBusStatus -DryRun ([bool]$DryRun)
                        }
                    }
                    elseif (-not $DryRun) {
                        Start-Sleep -Seconds 5
                        $verify = Test-McpHealth -Name $name -HealthUrl $healthUrl -McpUrl $mcpUrl -TimeoutSeconds $timeout
                        if ($verify.Healthy) {
                            Write-Host "  OK $name is healthy after restart" -ForegroundColor Green
                            $failureCount[$name] = 0
                            $restartAttempts[$name] = 0
                            $escalated[$name] = $false
                        }
                        else {
                            Write-Host "  FAIL $name still down after restart" -ForegroundColor Red
                        }
                    }
                }
                finally {
                    $restartMutex.ReleaseMutex()
                    $restartMutex.Dispose()
                }
            }
            elseif ($decision -eq "cooldown") {
                Write-Host "  INFO $name restart is in cooldown" -ForegroundColor DarkCyan
            }
            elseif ($decision -eq "escalate") {
                $escalated[$name] = $true
                Write-StructuredLog `
                    -CorrelationId $correlationId `
                    -Severity "CRITICAL" `
                    -Source "mcp-watchdog" `
                    -ErrorCode "${errorCode}_ESCALATED" `
                    -Message "$name exceeded its restart limit after $attempt failed health checks. Manual intervention required." `
                    -Context $context `
                    -LogPath $logPath | Out-Null

                $escalationBusStatus = "DISABLED"
                if ($wdCfg.publishToEventBus) {
                    $escalationBusStatus = Publish-ErrorEvent `
                        -Endpoint $wdCfg.eventBusEndpoint `
                        -CorrelationId $correlationId `
                        -Severity "CRITICAL" `
                        -Topic $topic `
                        -ErrorCode "${errorCode}_ESCALATED" `
                        -Message "${name}: restart limit exceeded - manual intervention required" `
                        -Context $context `
                        -DryRun ([bool]$DryRun)
                }
                if ($teamsEnabled) {
                    Send-TeamsAlert -Endpoint $teamsEndpoint -Channel $teamsChannel -CorrelationId $correlationId `
                        -Severity "CRITICAL" -ErrorCode "${errorCode}_ESCALATED" `
                        -Message "${name}: restart limit exceeded - manual intervention required" `
                        -BusStatus $escalationBusStatus -DryRun ([bool]$DryRun)
                }
            }
            else {
                Write-Host "  INFO $name requires manual intervention; restart limit reached" -ForegroundColor DarkYellow
            }
        }
    }

    # --- Governance guard ------------------------------------------------------
    # Beyond local MCP processes, the watchdog guards the governance content of
    # AGENTS.md and its .github/agents sub-files against external rewrites.
    $guard = $null
    if (-not $ObserveIntegration -and $wdCfg.PSObject.Properties.Name -contains 'governanceGuard') { $guard = $wdCfg.governanceGuard }
    if ($guard -and [bool]$guard.enabled) {
        $everyN = if ($guard.everyNPolls) { [int]$guard.everyNPolls } else { 10 }
        if (($pollNumber % $everyN) -eq 0) {
            $gov = Test-GovernanceIntegrity -Guard $guard -RepoRoot $repoRoot
            if ($gov.Healthy) {
                Write-Host "  OK governance intact (AGENTS.md + $($guard.guardedPath))" -ForegroundColor DarkGreen
            }
            else {
                $governanceHealthy = $false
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
                $guardBusStatus = "DISABLED"
                if ($wdCfg.publishToEventBus) {
                    $guardBusStatus = Publish-ErrorEvent `
                        -Endpoint $wdCfg.eventBusEndpoint `
                        -CorrelationId $correlationId `
                        -Severity ([string]$guard.severity) `
                        -Topic ([string]$guard.errorTopic) `
                        -ErrorCode ([string]$guard.errorCode) `
                        -Message "Agent governance drift detected: $($gov.Message)" `
                        -Context @{ detail = [string]$gov.Detail; guardedPath = [string]$guard.guardedPath } `
                        -DryRun ([bool]$DryRun)
                }
                if ($teamsEnabled) {
                    Send-TeamsAlert -Endpoint $teamsEndpoint -Channel $teamsChannel -CorrelationId $correlationId `
                        -Severity ([string]$guard.severity) -ErrorCode ([string]$guard.errorCode) `
                        -Message "Agent governance drift detected: $($gov.Message)" `
                        -BusStatus $guardBusStatus -DryRun ([bool]$DryRun)
                }
            }
        }
    }

    Write-Host ""

    if ($Once) {
        $unhealthyCount = @($failureCount.Values | Where-Object { $_ -gt 0 }).Count
        $exitCode = if ($unhealthyCount -gt 0 -or -not $governanceHealthy) { 1 } else { 0 }
        break
    }

    Start-Sleep -Seconds ([int]$wdCfg.pollIntervalSeconds)
    $pollNumber++

} while ($true)

Write-Host "KoreNet MCP Watchdog stopped @ $(Get-Timestamp)" -ForegroundColor DarkGray
if ($Once) { exit $exitCode }
}
finally {
    $script:instanceMutex.ReleaseMutex()
    $script:instanceMutex.Dispose()
}
