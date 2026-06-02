<#
.SYNOPSIS
    KoreNet MCP Server Watchdog — monitors all persistent HTTP MCP servers and auto-restarts crashed ones.

.DESCRIPTION
    Polls each KoreNet HTTP-based MCP server (korenet-mcp, eventbus-mcp, graph-mcp, runbook-mcp)
    on a configurable interval. If a server fails its health check, the watchdog:
      1. Logs a structured JSON error event (correlationId, severity, timestamp, source, error, context)
      2. Attempts to restart the server using its configured restart strategy (Docker or fallback CLI)
      3. Publishes a critical alert to korenet-infrastructure-errors via the EventBus REST endpoint
      4. Tracks consecutive failures and escalates severity after threshold

    stdio-based MCPs (azure-mcp, github, filesystem, memory, playwright, postgres, docker,
    kubernetes, sequential-thinking, azure-ai-foundry, microsoft-sentinel) are spawned
    on-demand by VS Code and do NOT require watchdog coverage.

.PARAMETER ConfigPath
    Path to mcp-servers.json. Defaults to the directory containing this script.

.PARAMETER Once
    Run a single health check pass and exit (useful for testing or scheduled tasks).

.PARAMETER DryRun
    Log what would happen but do not restart servers or publish events.

.EXAMPLE
    .\mcp-watchdog.ps1
    # Runs continuously, polling every 30 seconds (configured in mcp-servers.json)

.EXAMPLE
    .\mcp-watchdog.ps1 -Once -DryRun
    # Single pass, no side effects — prints health status of all servers

.NOTES
    Security: No secrets are stored in this script. EventBus calls use the configured endpoint.
    The watchdog never reads or writes payment, settlement, or ledger state.
    All restart operations are limited to MCP infrastructure processes — not AKS, not database ops.
#>

[CmdletBinding()]
param(
    [string]$ConfigPath = (Join-Path $PSScriptRoot "mcp-servers.json"),
    [switch]$Once,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

# ── Helpers ─────────────────────────────────────────────────────────────────────

function New-CorrelationId {
    return [System.Guid]::NewGuid().ToString("N").Substring(0, 12).ToUpper()
}

function Get-Timestamp {
    return [System.DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
}

function Write-StructuredLog {
    param(
        [string]$CorrelationId,
        [string]$Severity,        # CRITICAL, HIGH, MEDIUM, LOW, INFO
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

    # Console output — color-coded by severity
    $color = switch ($Severity) {
        "CRITICAL" { "Red" }
        "HIGH"     { "Yellow" }
        "MEDIUM"   { "Cyan" }
        "LOW"      { "Gray" }
        default    { "White" }
    }
    Write-Host "[$Severity] $(Get-Timestamp) | $Source | $ErrorCode | $Message" -ForegroundColor $color

    # Write to log file if path is configured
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

    # Try dedicated /health endpoint first, fall back to MCP endpoint
    foreach ($url in @($HealthUrl, $McpUrl)) {
        if (-not $url) { continue }
        try {
            $resp = Invoke-WebRequest -Uri $url -Method GET -TimeoutSec $TimeoutSeconds -UseBasicParsing -SkipHttpErrorCheck -ErrorAction Stop
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 500) {
                return @{ Healthy = $true; StatusCode = $resp.StatusCode; Url = $url }
            }
        }
        catch {
            # Connection refused or timeout — continue to next URL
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

    Write-Host "  → Attempting restart of '$name' using strategy: $strategy" -ForegroundColor Cyan

    if ($DryRun) {
        Write-Host "  [DryRun] Would execute: $command $($args_ -join ' ')" -ForegroundColor DarkGray
        return @{ Success = $true; Method = "dry-run"; Output = "DryRun — no action taken" }
    }

    # Primary restart (Docker)
    if ($strategy -eq "docker") {
        try {
            $proc = Start-Process -FilePath $command -ArgumentList $args_ -Wait -PassThru -NoNewWindow
            if ($proc.ExitCode -eq 0) {
                Write-Host "  ✓ Docker restart succeeded for '$name'" -ForegroundColor Green
                return @{ Success = $true; Method = "docker"; Output = "exit code 0" }
            }
            Write-Host "  ✗ Docker restart failed (exit $($proc.ExitCode)), trying fallback" -ForegroundColor Yellow
        }
        catch {
            Write-Host "  ✗ Docker restart error: $_  — trying fallback" -ForegroundColor Yellow
        }
    }
    elseif ($command) {
        # Primary restart for non-docker strategies (node / cli)
        try {
            $workDir = $Server.workingDirectory
            if ($workDir) {
                $proc = Start-Process -FilePath $command -ArgumentList $args_ -WorkingDirectory $workDir -PassThru -NoNewWindow
            }
            else {
                $proc = Start-Process -FilePath $command -ArgumentList $args_ -PassThru -NoNewWindow
            }

            Start-Sleep -Seconds 3

            if (-not $proc.HasExited) {
                Write-Host "  ✓ Primary process started for '$name' (PID: $($proc.Id))" -ForegroundColor Green
                return @{ Success = $true; Method = "$strategy"; Output = "PID $($proc.Id)" }
            }

            Write-Host "  ✗ Primary process exited immediately (code $($proc.ExitCode)), trying fallback" -ForegroundColor Yellow
        }
        catch {
            Write-Host "  ✗ Primary restart error: $_  — trying fallback" -ForegroundColor Yellow
        }
    }

    # Fallback restart (npx / CLI)
    $hasFallback = ($Server.PSObject.Properties.Name -contains 'fallbackRestartCommand') -and [bool]$Server.fallbackRestartCommand
    if ($hasFallback) {
        try {
            $fallbackCmd  = $Server.fallbackRestartCommand
            $fallbackArgs = $Server.fallbackRestartArgs
            $workDir      = $Server.workingDirectory

            Write-Host "  → Fallback: $fallbackCmd $($fallbackArgs -join ' ')" -ForegroundColor Cyan

            $proc = Start-Process -FilePath $fallbackCmd -ArgumentList $fallbackArgs `
                        -WorkingDirectory $workDir -PassThru -NoNewWindow
            Start-Sleep -Seconds 3  # Allow process to initialize

            if (-not $proc.HasExited) {
                Write-Host "  ✓ Fallback process started for '$name' (PID: $($proc.Id))" -ForegroundColor Green
                return @{ Success = $true; Method = "fallback-cli"; Output = "PID $($proc.Id)" }
            }
            Write-Host "  ✗ Fallback process exited immediately (code $($proc.ExitCode))" -ForegroundColor Red
            return @{ Success = $false; Method = "fallback-cli"; Output = "exited immediately" }
        }
        catch {
            Write-Host "  ✗ Fallback restart error: $_" -ForegroundColor Red
            return @{ Success = $false; Method = "fallback-cli"; Output = "$_" }
        }
    }

    return @{ Success = $false; Method = "none"; Output = "No restart strategy available" }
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

    # Safety gate: EventBus endpoint must be HTTPS and never file://
    if ($Endpoint -match '(?i)^file://') {
        Write-Host "  ⚠ Refusing EventBus publish: file:// endpoint is not allowed ($Endpoint)" -ForegroundColor DarkYellow
        return
    }
    if ($Endpoint -notmatch '^https://') {
        Write-Host "  ⚠ Refusing EventBus publish: endpoint must use https:// ($Endpoint)" -ForegroundColor DarkYellow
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
        if ($env:KORENET_MCP_JWT) {
            $headers['Authorization'] = "Bearer $($env:KORENET_MCP_JWT)"
        }

        Invoke-RestMethod -Uri $Endpoint -Method POST `
            -Body $payload -ContentType "application/json" `
            -Headers $headers `
            -TimeoutSec 10 -ErrorAction Stop | Out-Null
        Write-Host "  ✓ Error event published to $Topic" -ForegroundColor DarkGreen
    }
    catch {
        # EventBus itself may be down — log locally only, don't throw
        if ($_.Exception.Message -match '401') {
            Write-Host "  ⚠ EventBus publish unauthorized at $Endpoint (set KORENET_MCP_JWT for authenticated publish)" -ForegroundColor DarkYellow
        }
        else {
            Write-Host "  ⚠ Could not publish to EventBus ($Endpoint): $_" -ForegroundColor DarkYellow
        }
    }
}

# ── Load configuration ───────────────────────────────────────────────────────────

if (-not (Test-Path $ConfigPath)) {
    Write-Error "Config not found: $ConfigPath"
    exit 1
}

$config  = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$wdCfg   = $config.watchdog
$servers = $config.servers

# Ensure log directory exists
$logPath = $wdCfg.logPath
if ($logPath -and -not (Test-Path $logPath)) {
    New-Item -ItemType Directory -Path $logPath -Force | Out-Null
}

# Failure tracker: tracks consecutive failures per server
$failureCount = @{}
foreach ($srv in $servers) { $failureCount[$srv.name] = 0 }

Write-Host ""
Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "  KoreNet MCP Watchdog — started $(Get-Timestamp)" -ForegroundColor Cyan
Write-Host "  Config  : $ConfigPath" -ForegroundColor DarkGray
Write-Host "  Servers : $($servers.Count)" -ForegroundColor DarkGray
Write-Host "  Interval: $($wdCfg.pollIntervalSeconds)s | Timeout: $($wdCfg.healthTimeoutSeconds)s | DryRun: $DryRun" -ForegroundColor DarkGray
Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""

# ── Main watchdog loop ───────────────────────────────────────────────────────────

do {
    $correlationId = New-CorrelationId
    Write-Host "── Poll $correlationId @ $(Get-Timestamp)" -ForegroundColor DarkGray

    foreach ($server in $servers) {
        $name      = $server.name
        $healthUrl = $server.healthUrl
        $mcpUrl    = $server.mcpUrl
        $timeout   = [int]$wdCfg.healthTimeoutSeconds
        $severity  = $server.severity
        $errorCode = $server.errorCode
        $topic     = $server.errorTopic

        # Health check
        $result = Test-McpHealth -Name $name -HealthUrl $healthUrl -McpUrl $mcpUrl -TimeoutSeconds $timeout

        if ($result.Healthy) {
            if ($failureCount[$name] -gt 0) {
                Write-Host "  ✓ $name recovered (HTTP $($result.StatusCode))" -ForegroundColor Green
                $failureCount[$name] = 0
            }
            else {
                Write-Host "  ✓ $name OK (HTTP $($result.StatusCode))" -ForegroundColor DarkGreen
            }
            continue
        }

        # Server is down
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

        # Publish to EventBus (unless EventBus-mcp itself is the failed server — avoid recursion)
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
            Write-Host "  ⚠ eventbus-mcp is down — EventBus publish skipped to avoid recursion" -ForegroundColor DarkYellow
        }

        # Attempt restart if under threshold
        if ($attempt -le [int]$wdCfg.maxRestartAttempts) {
            $restartResult = Invoke-McpRestart -Server $server -CorrelationId $correlationId -DryRun ([bool]$DryRun)

            if ($restartResult.Success) {
                # Brief pause then verify recovery
                if (-not $DryRun) { Start-Sleep -Seconds 5 }
                $verify = Test-McpHealth -Name $name -HealthUrl $healthUrl -McpUrl $mcpUrl -TimeoutSeconds $timeout
                if ($verify.Healthy) {
                    Write-Host "  ✓ $name is healthy after restart" -ForegroundColor Green
                    $failureCount[$name] = 0
                }
                else {
                    Write-Host "  ✗ $name still down after restart" -ForegroundColor Red
                }
            }
        }
        elseif ($attempt -gt [int]$wdCfg.maxRestartAttempts) {
            Write-Host "  ✗ $name exceeded max restart attempts ($([int]$wdCfg.maxRestartAttempts)) — escalating to CRITICAL" -ForegroundColor Red

            # Escalate to CRITICAL on repeated failure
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
                -Message "${name}: $attempt consecutive failures, restart threshold exceeded — manual intervention required" `
                -Context $context `
                -DryRun ([bool]$DryRun)
        }
    }

    Write-Host ""

    if ($Once) { break }

    Start-Sleep -Seconds ([int]$wdCfg.pollIntervalSeconds)

} while ($true)

Write-Host "KoreNet MCP Watchdog stopped @ $(Get-Timestamp)" -ForegroundColor DarkGray
