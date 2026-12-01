#!/usr/bin/env powershell
<#
.SYNOPSIS
    Validates local watchdog recovery and VS Code MCP transport ownership.
#>

[CmdletBinding()]
param(
    [string]$RepoRoot = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
$repoRoot = (Resolve-Path $RepoRoot).Path
$mcpPath = Join-Path $repoRoot ".vscode\mcp.json"
$settingsPath = Join-Path $repoRoot ".vscode\settings.json"
$watchdogPath = Join-Path $repoRoot "infra\mcp-watchdog\mcp-servers.json"

$mcp = Get-Content $mcpPath -Raw | ConvertFrom-Json
$settings = Get-Content $settingsPath -Raw | ConvertFrom-Json
$watchdog = Get-Content $watchdogPath -Raw | ConvertFrom-Json
$watchdogNames = @($watchdog.servers | ForEach-Object { $_.name })
$aliases = @{
    "korenet-fleet-topology-mcp" = "korenet-mcp"
}
$errors = [System.Collections.Generic.List[string]]::new()

foreach ($file in @(
    "mcp-watchdog.ps1", "mcp-health.ps1", "mcp-notifications.ps1", "mcp-process.ps1",
    "start-mcp-servers.ps1", "mcp-watchdog-supervisor.ps1", "health-check.ps1"
)) {
    $path = Join-Path (Join-Path $repoRoot "infra\mcp-watchdog") $file
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        $errors.Add("Required watchdog lifecycle script is missing: $path")
    }
}

function Get-OptionalProperty {
    param($Object, [string]$Name)
    if ($null -eq $Object) { return $null }
    $property = $Object.PSObject.Properties[$Name]
    if ($null -eq $property) { return $null }
    return $property.Value
}

$httpServers = @($mcp.servers.PSObject.Properties | Where-Object {
    (Get-OptionalProperty $_.Value "type") -eq "http"
})
$stdioServers = @($mcp.servers.PSObject.Properties | Where-Object {
    (Get-OptionalProperty $_.Value "type") -eq "stdio"
})

$duplicates = @($watchdogNames | Group-Object | Where-Object Count -gt 1)
foreach ($duplicate in $duplicates) {
    $errors.Add("Duplicate watchdog server name '$($duplicate.Name)'")
}

foreach ($server in $httpServers) {
    $url = [string](Get-OptionalProperty $server.Value "url")
    $uri = $null
    if (-not [Uri]::TryCreate($url, [UriKind]::Absolute, [ref]$uri) -or
        $uri.Scheme -notin @("http", "https")) {
        $errors.Add("HTTP MCP '$($server.Name)' has an invalid URL")
        continue
    }
    if (-not $uri.IsLoopback) {
        if ($uri.Scheme -ne "https") {
            $errors.Add("Remote HTTP MCP '$($server.Name)' must use HTTPS")
        }
        continue
    }

    $covered = $server.Name -in $watchdogNames
    if (-not $covered -and $aliases.ContainsKey($server.Name)) {
        $covered = $aliases[$server.Name] -in $watchdogNames
    }
    if (-not $covered) {
        $errors.Add("Local HTTP MCP '$($server.Name)' is missing from mcp-servers.json")
    }
}

$localCount = 0
$remoteCount = 0
foreach ($server in $watchdog.servers) {
    $name = [string](Get-OptionalProperty $server "name")
    $healthUrl = [string](Get-OptionalProperty $server "healthUrl")
    $healthUri = $null
    if ([string]::IsNullOrWhiteSpace($name) -or
        -not [Uri]::TryCreate($healthUrl, [UriKind]::Absolute, [ref]$healthUri) -or
        $healthUri.Scheme -notin @("http", "https")) {
        $errors.Add("Watchdog entry '$name' has an invalid name or health URL")
        continue
    }

    $mcpUrl = [string](Get-OptionalProperty $server "mcpUrl")
    if ($mcpUrl) {
        $mcpUri = $null
        if (-not [Uri]::TryCreate($mcpUrl, [UriKind]::Absolute, [ref]$mcpUri) -or
            $mcpUri.Scheme -notin @("http", "https") -or
            $mcpUri.IsLoopback -ne $healthUri.IsLoopback) {
            $errors.Add("Watchdog entry '$name' has an invalid or mixed-ownership MCP URL")
            continue
        }
        if (-not $mcpUri.IsLoopback -and $mcpUri.Scheme -ne "https") {
            $errors.Add("Remote MCP '$name' must use an HTTPS MCP endpoint")
        }
    }

    if (-not $healthUri.IsLoopback) {
        $remoteCount++
        if ($healthUri.Scheme -ne "https") {
            $errors.Add("Remote MCP '$name' must use an HTTPS health endpoint")
        }
        continue
    }

    $localCount++
    $strategy = [string](Get-OptionalProperty $server "restartStrategy")
    if ($strategy -eq "local-process") {
        $command = [string](Get-OptionalProperty $server "restartCommand")
        $arguments = @(Get-OptionalProperty $server "restartArgs")
    }
    elseif ($strategy -eq "docker") {
        $dockerCommand = [string](Get-OptionalProperty $server "restartCommand")
        $dockerArguments = @(Get-OptionalProperty $server "restartArgs")
        if ($dockerCommand -notin @("docker", "docker.exe") -or $dockerArguments.Count -ne 2 -or
            $dockerArguments[0] -ne "restart" -or $dockerArguments[1] -ne $name) {
            $errors.Add("Local MCP '$name' has an invalid Docker restart mapping")
        }
        $command = [string](Get-OptionalProperty $server "fallbackRestartCommand")
        $arguments = @(Get-OptionalProperty $server "fallbackRestartArgs")
    }
    else {
        $errors.Add("Local MCP '$name' has unsupported restart strategy '$strategy'")
        continue
    }

    if ($command -notin @("node", "node.exe") -or
        $arguments.Count -eq 0 -or [string]$arguments[0] -notmatch '\.js$') {
        $errors.Add("Local MCP '$name' has no Node restart script")
        continue
    }
    $scriptPath = [string]$arguments[0]
    if (-not [System.IO.Path]::IsPathRooted($scriptPath)) {
        $scriptPath = Join-Path $repoRoot $scriptPath
    }
    if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) {
        $errors.Add("Local MCP '$name' restart script does not exist: $scriptPath")
    }
}

if ($stdioServers.Count -gt 0 -and $settings.'chat.mcp.autostart' -ne "newAndOutdated") {
    $errors.Add("VS Code stdio MCP autostart must be 'newAndOutdated'")
}

if ($errors.Count -gt 0) {
    foreach ($message in $errors) { [Console]::Error.WriteLine($message) }
    exit 1
}

[ordered]@{
    status = "PASS"
    httpConfigured = $httpServers.Count
    httpWatchdogEntries = $watchdog.servers.Count
    stdioConfigured = $stdioServers.Count
    stdioAutostart = $settings.'chat.mcp.autostart'
    localPersistent = $localCount
    remoteObserved = $remoteCount
} | ConvertTo-Json