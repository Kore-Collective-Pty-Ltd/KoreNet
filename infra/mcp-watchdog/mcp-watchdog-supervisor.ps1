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

if (-not (Test-Path $logDirectory)) {
    New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
}

function Write-SupervisorLog {
    param([string]$Level, [string]$Message)

    $entry = [ordered]@{
        correlationId = [guid]::NewGuid().ToString()
        severity = $Level
        timestamp = [DateTime]::UtcNow.ToString("o")
        source = "mcp-watchdog-supervisor"
        message = $Message
    } | ConvertTo-Json -Compress
    Add-Content -Path $supervisorLog -Value $entry -Encoding UTF8
}

if (-not $SkipServerStartup) {
    try {
        & $startScript
    }
    catch {
        Write-SupervisorLog -Level "HIGH" -Message "Initial MCP startup failed: $($_.Exception.Message)"
    }
}

while ($true) {
    try {
        Write-SupervisorLog -Level "INFO" -Message "Starting MCP watchdog"
        & $watchdogScript -ConfigPath $configPath
        Write-SupervisorLog -Level "HIGH" -Message "MCP watchdog exited; restarting"
    }
    catch {
        Write-SupervisorLog -Level "HIGH" -Message "MCP watchdog crashed: $($_.Exception.Message)"
    }

    [Threading.ManualResetEventSlim]::new($false).Wait(5000)
}