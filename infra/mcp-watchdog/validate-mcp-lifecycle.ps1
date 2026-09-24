#!/usr/bin/env powershell
<#
.SYNOPSIS
    Validates that every configured MCP has an autostart and recovery owner.
#>

[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$mcpPath = Join-Path $repoRoot ".vscode\mcp.json"
$settingsPath = Join-Path $repoRoot ".vscode\settings.json"
$watchdogPath = Join-Path $PSScriptRoot "mcp-servers.json"
$serversDirectory = Join-Path $PSScriptRoot "servers"

$mcp = Get-Content $mcpPath -Raw | ConvertFrom-Json
$settings = Get-Content $settingsPath -Raw | ConvertFrom-Json
$watchdog = Get-Content $watchdogPath -Raw | ConvertFrom-Json
$watchdogNames = @($watchdog.servers | ForEach-Object { $_.name })
$aliases = @{
    "korenet-fleet-topology-mcp" = "korenet-mcp"
}
$errors = [System.Collections.Generic.List[string]]::new()

$httpServers = @($mcp.servers.PSObject.Properties | Where-Object { $_.Value.type -eq "http" })
$stdioServers = @($mcp.servers.PSObject.Properties | Where-Object { $_.Value.type -eq "stdio" })

foreach ($server in $httpServers) {
    $covered = $server.Name -in $watchdogNames
    if (-not $covered -and $aliases.ContainsKey($server.Name)) {
        $covered = $aliases[$server.Name] -in $watchdogNames
    }
    if (-not $covered) {
        $errors.Add("HTTP MCP '$($server.Name)' is missing from mcp-servers.json")
    }
}

foreach ($server in $watchdog.servers) {
    $isLocal = $server.healthUrl -match "127\.0\.0\.1|localhost"
    if ($isLocal) {
        if (-not $server.fallbackRestartCommand -or $server.fallbackRestartCommand -ne "node") {
            $errors.Add("Local MCP '$($server.name)' has no Node fallback restart command")
            continue
        }
        $scriptPath = Join-Path $repoRoot ([string]$server.fallbackRestartArgs[0])
        if (-not (Test-Path $scriptPath)) {
            $errors.Add("Local MCP '$($server.name)' restart script does not exist: $scriptPath")
        }
    }
    elseif ($server.healthUrl -notmatch "^https://") {
        $errors.Add("Remote MCP '$($server.name)' must use an HTTPS health endpoint")
    }
}

if ($stdioServers.Count -gt 0 -and $settings.'chat.mcp.autostart' -ne "newAndOutdated") {
    $errors.Add("VS Code stdio MCP autostart must be 'newAndOutdated'")
}

if ($errors.Count -gt 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

[ordered]@{
    status = "PASS"
    httpConfigured = $httpServers.Count
    httpWatchdogEntries = $watchdog.servers.Count
    stdioConfigured = $stdioServers.Count
    stdioAutostart = $settings.'chat.mcp.autostart'
    localPersistent = @($watchdog.servers | Where-Object { $_.healthUrl -match "127\.0\.0\.1|localhost" }).Count
    remoteObserved = @($watchdog.servers | Where-Object { $_.healthUrl -notmatch "127\.0\.0\.1|localhost" }).Count
} | ConvertTo-Json