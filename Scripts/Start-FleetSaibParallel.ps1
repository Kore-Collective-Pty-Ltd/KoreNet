<#
.SYNOPSIS
    Provision Sovereign Agent Identity Bundles (SAIB) for the fleet in parallel (20 workers)
    and start KoreNet MCP servers.
.DESCRIPTION
    Phase 1 identity rollout:
      1. Install Python MCP runtime dependencies
      2. Provision LICK + JWT + mTLS for all production agents (parallel workers=20)
      3. Start MCP HTTP servers (9091-9094)
      4. Write fleet activation status
.PARAMETER Workers
    Max parallel provisioning workers (default 20).
.PARAMETER Limit
    Optional cap on number of agents to provision.
.PARAMETER SkipMcpStart
    Skip MCP server startup after provisioning.
.PARAMETER PushKeyVault
    Attempt to push LICK/JWT secrets to Azure Key Vault (requires az login).
.EXAMPLE
    .\Scripts\Start-FleetSaibParallel.ps1 -Workers 20 -PushKeyVault
#>
param(
    [int]$Workers = 20,
    [int]$Limit = 0,
    [switch]$SkipMcpStart,
    [switch]$PushKeyVault
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path $PSScriptRoot -Parent
Set-Location $RepoRoot

function Write-JsonLog {
    param([string]$Level, [string]$Message, [hashtable]$Fields = @{})
    $entry = @{
        level     = $Level
        message   = $Message
        timestamp = (Get-Date).ToUniversalTime().ToString('o')
    }
    foreach ($k in $Fields.Keys) { $entry[$k] = $Fields[$k] }
    Write-Host ($entry | ConvertTo-Json -Compress)
}

Write-JsonLog 'INFO' 'Start-FleetSaibParallel: installing Python dependencies'
python -m pip install --user mcp pydantic uvicorn starlette httpx PyYAML cryptography PyJWT *> $null

$provisionArgs = @(
    'Scripts/provision_fleet_saib_parallel.py',
    '--workers', $Workers
)
if ($Limit -gt 0) {
    $provisionArgs += @('--limit', $Limit)
}

Write-JsonLog 'INFO' 'Start-FleetSaibParallel: provisioning SAIB bundles' @{ workers = $Workers }
& python @provisionArgs
$provisionExit = $LASTEXITCODE
if ($provisionExit -ne 0 -and $provisionExit -ne 2) {
    throw "SAIB provisioning failed with exit code $provisionExit"
}

if (-not $SkipMcpStart) {
    Write-JsonLog 'INFO' 'Start-FleetSaibParallel: starting MCP servers'
    & (Join-Path $RepoRoot 'infra\mcp-watchdog\start-mcp-servers.ps1')
    if ($LASTEXITCODE -ne 0) {
        throw "MCP startup failed with exit code $LASTEXITCODE"
    }
}

if ($PushKeyVault) {
    Write-JsonLog 'INFO' 'Start-FleetSaibParallel: pushing SAIB to Key Vault' @{ vault = 'koreconfigsa'; workers = $Workers }
    & python Scripts/push_fleet_saib_keyvault.py --workers $Workers --vault-name koreconfigsa
    if ($LASTEXITCODE -ne 0) {
        Write-JsonLog 'WARN' 'Key Vault push had partial failures - see keyvault-push-report.json'
    }
}

$reportPath = Join-Path $RepoRoot 'infra/agent-identity/provision-report.json'
$statusPath = Join-Path $RepoRoot 'infra/agent-identity/fleet-activation-status.json'
if (Test-Path $reportPath) {
    $report = Get-Content $reportPath -Raw | ConvertFrom-Json
    $status = @{
        activatedAt   = (Get-Date).ToUniversalTime().ToString('o')
        workers       = $Workers
        provisioned   = $report.provisioned
        failed        = $report.failed
        mcpStarted    = (-not $SkipMcpStart)
        keyVaultPush  = [bool]$PushKeyVault
        phase         = '1-identity'
        correlationId = [guid]::NewGuid().ToString()
    }
    $status | ConvertTo-Json -Depth 6 | Set-Content -Path $statusPath -Encoding UTF8
    Write-JsonLog 'INFO' 'Fleet SAIB activation complete' @{
        provisioned = $report.provisioned
        failed      = $report.failed
        statusFile  = $statusPath
    }
}

if ($provisionExit -eq 2) {
    Write-JsonLog 'WARN' 'Some agents failed provisioning - see provision-report.json'
    exit 2
}
exit 0
