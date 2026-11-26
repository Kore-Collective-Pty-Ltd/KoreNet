<#
.SYNOPSIS
    Observe MCP integration endpoints without restarting remote services.
.DESCRIPTION
    Uses the shared watchdog health and error-reporting paths. Local process
    recovery is handled separately by mcp-watchdog.ps1.
#>
[CmdletBinding()]
param(
    [switch]$Continuous,
    [int]$IntervalSeconds = 30,
    [int]$MaxRestarts = 3,
    [string]$ConfigPath = "",
    [string]$WatchdogConfigPath = "",
    [switch]$DryRun
)

if ($IntervalSeconds -lt 1 -or $MaxRestarts -lt 0) {
    throw "IntervalSeconds must be positive and MaxRestarts must not be negative."
}

$watchdog = Join-Path $PSScriptRoot "mcp-watchdog.ps1"
if (-not (Test-Path -LiteralPath $watchdog -PathType Leaf)) {
    throw "MCP watchdog script not found: $watchdog"
}

Write-Host "Integration health checks are observation-only; local recovery is managed by mcp-watchdog.ps1."
$parameters = @{
    ObserveIntegration = $true
    PollIntervalSeconds = $IntervalSeconds
    MaxRestartAttempts = $MaxRestarts
}
if (-not $Continuous) { $parameters.Once = $true }
if ($ConfigPath) { $parameters.IntegrationConfigPath = $ConfigPath }
if ($WatchdogConfigPath) { $parameters.ConfigPath = $WatchdogConfigPath }
if ($DryRun) { $parameters.DryRun = $true }

& $watchdog @parameters
if (-not $Continuous) { exit $LASTEXITCODE }
