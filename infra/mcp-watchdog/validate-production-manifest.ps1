<#
.SYNOPSIS
    Validates the production MCP integration manifest for publish safety.
.DESCRIPTION
    Enforces production-only constraints for `agent-mcp-integration.production.json`:
    - No localhost/loopback URLs
    - HTTPS required for HTTP MCP endpoints
    - No placeholder/stub/unimplemented tool declarations
    - Required fields present for each MCP server
.EXAMPLE
    .\validate-production-manifest.ps1
#>
param(
    [string]$ConfigPath = (Join-Path $PSScriptRoot 'agent-mcp-integration.production.json')
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path $ConfigPath)) {
    Write-Error ('Production manifest not found: {0}' -f $ConfigPath)
    exit 1
}

try {
    $config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
}
catch {
    Write-Error ('Failed to parse JSON from {0}.' -f $ConfigPath)
    exit 1
}

$failures = New-Object System.Collections.Generic.List[string]

if (-not $config.mcpServers) {
    $failures.Add('Missing top-level mcpServers object.')
}

$blockedToolPatterns = @(
    '(?i)\bstub\b',
    '(?i)\bunimplemented\b',
    '(?i)\bplaceholder\b',
    '(?i)\btodo\b'
)

$blockedToolNames = @(
    '^sentinel\.incidents$',
    '^sentinel\.alerts$',
    '^sentinel\.hunting$',
    '^sentinel\.entities$'
)

$serverNames = @($config.mcpServers.PSObject.Properties.Name)
if ($serverNames.Count -eq 0) {
    $failures.Add('mcpServers is empty; at least one server is required.')
}

foreach ($serverName in $serverNames) {
    $serverConfig = $config.mcpServers.$serverName

    if (-not $serverConfig.applyToAgents) {
        $failures.Add("[$serverName] Missing applyToAgents.")
    }

    $isHttp = ($serverConfig.type -eq 'http') -or [bool]$serverConfig.url

    if ($isHttp) {
        if (-not $serverConfig.url) {
            $failures.Add("[$serverName] HTTP MCP server missing url.")
        }
        else {
            if ($serverConfig.url -notmatch '^https://') {
                $failures.Add("[$serverName] url must start with https:// (found: $($serverConfig.url)).")
            }
            if ($serverConfig.url -match '(?i)^file://') {
                $failures.Add("[$serverName] url must not use file:// (found: $($serverConfig.url)).")
            }
            if ($serverConfig.url -match '(?i)(localhost|127\.0\.0\.1|::1)') {
                $failures.Add("[$serverName] url must not target localhost/loopback (found: $($serverConfig.url)).")
            }
        }

        if (-not $serverConfig.healthEndpoint) {
            $failures.Add("[$serverName] HTTP MCP server missing healthEndpoint.")
        }
        else {
            if ($serverConfig.healthEndpoint -notmatch '^https://') {
                $failures.Add("[$serverName] healthEndpoint must start with https:// (found: $($serverConfig.healthEndpoint)).")
            }
            if ($serverConfig.healthEndpoint -match '(?i)^file://') {
                $failures.Add("[$serverName] healthEndpoint must not use file:// (found: $($serverConfig.healthEndpoint)).")
            }
            if ($serverConfig.healthEndpoint -match '(?i)(localhost|127\.0\.0\.1|::1)') {
                $failures.Add("[$serverName] healthEndpoint must not target localhost/loopback (found: $($serverConfig.healthEndpoint)).")
            }
        }
    }

    if ($serverConfig.tools) {
        foreach ($tool in @($serverConfig.tools)) {
            foreach ($pattern in $blockedToolPatterns) {
                if ($tool -match $pattern) {
                    $failures.Add("[$serverName] Tool '$tool' matches blocked placeholder/stub pattern '$pattern'.")
                }
            }
            foreach ($pattern in $blockedToolNames) {
                if ($tool -match $pattern) {
                    $failures.Add("[$serverName] Tool '$tool' is blocked in production profile.")
                }
            }
        }
    }
}

if ($failures.Count -gt 0) {
    Write-Host ('Validation FAILED for {0}' -f $ConfigPath) -ForegroundColor Red
    foreach ($f in $failures) {
        Write-Host " - $f" -ForegroundColor Red
    }
    exit 1
}

Write-Host ('Validation PASSED for {0}' -f $ConfigPath) -ForegroundColor Green
exit 0
