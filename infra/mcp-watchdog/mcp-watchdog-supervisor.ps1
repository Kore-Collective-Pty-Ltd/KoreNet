#!/usr/bin/env powershell
<#
.SYNOPSIS
    Starts local MCP servers and continuously supervises the MCP watchdog.

.DESCRIPTION
    Intended for per-user Windows logon autostart when Task Scheduler policy
    prevents task registration. The watchdog restarts failed local HTTP MCPs;
    this supervisor restarts the watchdog itself if it exits unexpectedly.
#>

[CmdletBinding()]
param(
    [switch]$SkipServerStartup
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$startScript = Join-Path $PSScriptRoot "start-mcp-servers.ps1"
$watchdogScript = Join-Path $PSScriptRoot "mcp-watchdog.ps1"
$configPath = Join-Path $PSScriptRoot "mcp-servers.json"
$logDirectory = Join-Path $PSScriptRoot "logs"
$supervisorLog = Join-Path $logDirectory "mcp-watchdog-supervisor.log"
$logPath = $logDirectory

if (-not (Test-Path $logDirectory)) {
    New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
}

function Write-SupervisorLog {
    param([string]$Level, [string]$Message, [string]$CorrelationId = [guid]::NewGuid().ToString())

    $timestamp = [DateTime]::UtcNow.ToString("o")
    $entry = [ordered]@{
        correlationId = $CorrelationId
        causationId = $CorrelationId
        severity = $Level
        timestamp = $timestamp
        timestampUtc = $timestamp
        eventType = "watchdog.supervisor"
        source = "mcp-watchdog-supervisor"
        message = $Message
    } | ConvertTo-Json -Compress
    Add-Content -Path $supervisorLog -Value $entry -Encoding UTF8
}

$notificationScript = Join-Path $PSScriptRoot "mcp-notifications.ps1"
if (-not (Test-Path -LiteralPath $notificationScript -PathType Leaf)) {
    Write-SupervisorLog -Level "HIGH" -Message "Watchdog notification helper is missing; supervisor cannot report failures."
    throw "Watchdog notification helper not found: $notificationScript"
}
. $notificationScript

function Update-SupervisorNotificationConfig {
    $script:wdCfg = [pscustomobject]@{
        publishToEventBus = $false
        eventBusEndpoint = ""
        publishToTeams = $false
        teamsEndpoint = ""
        teamsChannel = ""
    }
    try {
        $loaded = Get-Content -LiteralPath $configPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
        $watchdogProperty = $loaded.PSObject.Properties["watchdog"]
        if ($null -eq $watchdogProperty -or $null -eq $watchdogProperty.Value) {
            throw "Watchdog notification configuration is missing."
        }
        foreach ($name in @("publishToEventBus", "eventBusEndpoint", "publishToTeams", "teamsEndpoint", "teamsChannel")) {
            $property = $watchdogProperty.Value.PSObject.Properties[$name]
            if ($null -ne $property) { $script:wdCfg.$name = $property.Value }
        }
        return $true
    }
    catch {
        Write-SupervisorLog -Level "HIGH" -Message "Watchdog notification configuration is unavailable; failures can only be logged locally."
        return $false
    }
}

function Report-SupervisorFailure {
    param([string]$ErrorCode, [string]$Message, [hashtable]$Context)

    $correlationId = New-CorrelationId
    Write-SupervisorLog -Level "HIGH" -Message $Message -CorrelationId $correlationId
    Write-StructuredLog -CorrelationId $correlationId -Severity "HIGH" -Source "mcp-watchdog-supervisor" `
        -ErrorCode $ErrorCode -Message $Message -Context $Context -LogPath $logPath | Out-Null
    $configAvailable = Update-SupervisorNotificationConfig
    if (-not $configAvailable) { return }

    $busStatus = "DISABLED"
    if ($wdCfg.publishToEventBus) {
        $busStatus = Publish-ErrorEvent -Endpoint $wdCfg.eventBusEndpoint -CorrelationId $correlationId `
            -Severity "HIGH" -Topic "korenet-infrastructure-errors" -ErrorCode $ErrorCode `
            -Message $Message -Context $Context -DryRun $false -Source "mcp-watchdog-supervisor"
    }
    if ($wdCfg.publishToTeams) {
        Send-TeamsAlert -Endpoint $wdCfg.teamsEndpoint -Channel $wdCfg.teamsChannel -CorrelationId $correlationId `
            -Severity "HIGH" -ErrorCode $ErrorCode -Message $Message -BusStatus $busStatus `
            -DryRun $false -Source "mcp-watchdog-supervisor"
    }
}

if (-not $SkipServerStartup) {
    try {
        & $startScript
        if ($LASTEXITCODE -ne 0) {
            Report-SupervisorFailure -ErrorCode "MCP_STARTUP_FAILED" `
                -Message "Initial MCP startup failed" -Context @{ exitCode = $LASTEXITCODE }
        }
    }
    catch {
        Report-SupervisorFailure -ErrorCode "MCP_STARTUP_FAILED" `
            -Message "Initial MCP startup failed" -Context @{ exceptionType = $_.Exception.GetType().Name }
    }
}

$lastWatchdogAlertUtc = [datetime]::MinValue
while ($true) {
    try {
        Write-SupervisorLog -Level "INFO" -Message "Starting MCP watchdog"
        & $watchdogScript -ConfigPath $configPath
        $errorCode = "MCP_WATCHDOG_EXITED"
        $errorContext = @{ exitCode = $LASTEXITCODE }
    }
    catch {
        $errorCode = "MCP_WATCHDOG_CRASHED"
        $errorContext = @{ exceptionType = $_.Exception.GetType().Name }
    }

    $message = "MCP watchdog exited unexpectedly; supervisor will retry"
    $now = [datetime]::UtcNow
    if (($now - $lastWatchdogAlertUtc).TotalSeconds -ge 300) {
        Report-SupervisorFailure -ErrorCode $errorCode -Message $message -Context $errorContext
        $lastWatchdogAlertUtc = $now
    }
    else {
        Write-SupervisorLog -Level "HIGH" -Message $message
    }
    Start-Sleep -Seconds 5
}