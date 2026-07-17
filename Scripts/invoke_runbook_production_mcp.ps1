[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$RunbookId,

    [Parameter(Mandatory = $true)]
    [string]$ConfirmationPhrase,

    [Parameter()]
    [string]$ParametersJson = '{}',

    [Parameter()]
    [string]$ParametersFile,

    [Parameter()]
    [ValidateSet('LOW','MEDIUM','HIGH','CRITICAL')]
    [string]$Severity = 'CRITICAL',

    [Parameter()]
    [string]$Endpoint = 'https://mcp-runbook-executor.korenet.cloud/mcp',

    [Parameter()]
    [string]$FallbackEndpoint = 'http://localhost:9094/mcp'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = (Resolve-Path (Join-Path $scriptDir '..')).Path
$invokerRoot = Join-Path $repoRoot 'Tools\runbook-executor'

if (-not (Test-Path $invokerRoot)) {
    throw "Runbook invoker not found: $invokerRoot"
}

Set-Location $invokerRoot

Write-Host "Invoking runbook via production MCP..." -ForegroundColor Cyan
Write-Host "runbookId=$RunbookId" -ForegroundColor Gray
Write-Host "endpoint=$Endpoint" -ForegroundColor Gray
Write-Host "fallbackEndpoint=$FallbackEndpoint" -ForegroundColor Gray

$npxArgs = @(
    'ts-node',
    'src/invokeRunbook.ts',
    '--endpoint', $Endpoint,
    '--fallback-endpoint', $FallbackEndpoint,
    '--runbook-id', $RunbookId,
    '--confirmation-phrase', $ConfirmationPhrase,
    '--severity', $Severity
)

if (-not [string]::IsNullOrWhiteSpace($ParametersFile)) {
    $resolvedParametersFile = (Resolve-Path $ParametersFile).Path
    $npxArgs += @('--parameters-file', $resolvedParametersFile)
    Write-Host "parametersFile=$resolvedParametersFile" -ForegroundColor Gray
}
else {
    $npxArgs += @('--parameters-json', $ParametersJson)
}

& npx @npxArgs
if ($LASTEXITCODE -ne 0) {
    throw "Production MCP runbook invocation failed (exit code $LASTEXITCODE)."
}
