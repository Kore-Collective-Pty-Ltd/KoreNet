#Requires -Version 7.0
<#
.SYNOPSIS
  Aligns appsettings and k8s manifests to managed Azure Redis and Service Bus.
.DESCRIPTION
  Replaces in-cluster Redis and RabbitMQ host patterns with managed endpoints.
  Legacy database configuration requires an explicit Azure SQL migration; never rewrite database hosts.
  Run from repo root: pwsh Scripts/Align-ManagedServicesConfig.ps1
#>
param(
    [switch]$WhatIf
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

$managed = @{
    'redis-master.korenet:6379' = 'korenet-redis.redis.cache.windows.net:6380'
    'redis-master.korenet.svc.cluster.local:6379' = 'korenet-redis.redis.cache.windows.net:6380'
    'korenet-redis-master.korenet-prod.svc.cluster.local:6379' = 'korenet-redis.redis.cache.windows.net:6380'
    'redis:6379' = '${REDIS_CONNECTION_STRING}'
    'rabbitmq.korenet:5672' = 'korenet-servicebus.servicebus.windows.net'
    'rabbitmq.korenet.svc.cluster.local' = 'korenet-servicebus.servicebus.windows.net'
    'korenet-rabbitmq.korenet-prod.svc.cluster.local' = 'korenet-servicebus.servicebus.windows.net'
}

$scanRoots = @(
    @{ Path = $root;                              Filter = 'appsettings.json'; Recurse = $true  }
    @{ Path = (Join-Path $root 'k8s');            Filter = '*.yaml';          Recurse = $true  }
    @{ Path = (Join-Path $root 'Infrastructure'); Filter = '*.yaml';          Recurse = $true  }
    @{ Path = (Join-Path $root 'config');         Filter = '*.json';          Recurse = $false }
)

$files = foreach ($s in $scanRoots) {
    if (Test-Path $s.Path) {
        $params = @{ Path = $s.Path; Filter = $s.Filter; ErrorAction = 'SilentlyContinue' }
        if ($s.Recurse) { $params.Recurse = $true }
        Get-ChildItem @params | Where-Object { $_.FullName -notmatch '\\(bin|obj|node_modules)\\' }
    }
}
# Fail before changing any files when a legacy database provider is present.
# Host substitution cannot migrate SQL dialect, driver, schema or identity.
# Report only filenames, never the connection strings or credentials.
$legacyDatabaseFiles = @(
    foreach ($file in $files) {
        $content = Get-Content $file.FullName -Raw
        if ($content -match '(?i)\bpostgres(?:ql)?\b') {
            $file.FullName
        }
    }
)
if ($legacyDatabaseFiles.Count -gt 0) {
    foreach ($path in $legacyDatabaseFiles) {
        Write-Warning "Database migration review required: $path"
    }
    throw "Legacy database configuration found; no managed-service substitutions applied. Use the governed Azure SQL migration procedure."
}

$updated = 0
foreach ($file in $files) {
    $content = Get-Content $file.FullName -Raw
    $orig = $content
    foreach ($k in $managed.Keys) { $content = $content.Replace($k, $managed[$k]) }
    if ($content -ne $orig) {
        if ($WhatIf) { Write-Host "[WhatIf] $($file.FullName)" }
        else {
            Set-Content $file.FullName $content -NoNewline
            Write-Host "Updated $($file.FullName)"
        }
        $updated++
    }
}
Write-Host "Done. Files touched: $updated"
