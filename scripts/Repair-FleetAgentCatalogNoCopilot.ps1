#Requires -Version 7.0
<#
.SYNOPSIS
  Update a stuck fleet LOB app in the tenant catalog without deleting it.

.DESCRIPTION
  When Copilot declarative validation blocks catalog updates (RAI Jailbreak, plugin mismatch),
  or Teams Admin will not let you delete the app, publish a bot-only manifest revision instead.

  This removes copilotAgents and Copilot plugin files from the package, bumps manifest version,
  and POSTs a new app definition to the existing teamsAppId. The Teams bot keeps working;
  Copilot declarative agent can be re-added later with a full ZIP once content passes validation.

.PARAMETER Agent
  Fleet folder slug, e.g. the-scribe

.PARAMETER NewVersion
  Manifest version for the repair upload. Must be higher than the version currently in catalog.

.EXAMPLE
  pwsh -File Scripts/Repair-FleetAgentCatalogNoCopilot.ps1 -Agent the-scribe -NewVersion 80.0.8
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)]
    [string]$Agent,
    [string]$NewVersion = '',
    [string]$TeamsAppId = ''
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$agentDir = Join-Path $root "MSTeamsNotification.Module/TeamsAgentManifests/$Agent"
$manifestPath = Join-Path $agentDir 'manifest.json'
$repairDir = Join-Path $env:TEMP "korenet-catalog-repair-$Agent"
$repairZip = Join-Path $env:TEMP "$Agent-botonly-repair.zip"

function Get-GraphErrorDetail {
    param($ErrorRecord)
    if ($ErrorRecord.Exception.Response) {
        try {
            $reader = [System.IO.StreamReader]::new($ErrorRecord.Exception.Response.GetResponseStream())
            return $reader.ReadToEnd()
        } catch { }
    }
    return [string]$ErrorRecord.Exception.Message
}

function Get-ExistingTeamsAppId {
    param(
        [string]$ExternalId,
        [string[]]$DisplayNames = @()
    )
    try {
        $filter = [uri]::EscapeDataString("externalId eq '$ExternalId'")
        $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$filter"
        $resp = Invoke-MgGraphRequest -Method GET -Uri $uri
        if (@($resp.value).Count -gt 0) { return $resp.value[0].id }
    } catch { }

    $next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
    while ($next) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $next
        foreach ($app in @($page.value)) {
            if ($app.externalId -eq $ExternalId) { return $app.id }
            foreach ($name in $DisplayNames) {
                if ($name -and $app.displayName -eq $name) { return $app.id }
            }
        }
        $next = $page.'@odata.nextLink'
    }
    return $null
}

if (-not (Test-Path $manifestPath)) { throw "Manifest not found: $manifestPath" }

& (Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1') -Mode Publish

$manifest = Get-Content $manifestPath -Raw -Encoding utf8 | ConvertFrom-Json
$externalId = [string]$manifest.id
$displayName = [string]$manifest.name.short

if ($manifest.PSObject.Properties.Name -contains 'copilotAgents') {
    $manifest.PSObject.Properties.Remove('copilotAgents')
}

if ([string]::IsNullOrWhiteSpace($NewVersion)) {
    $parts = ([string]$manifest.version).Split('.')
    if ($parts.Count -ge 3 -and [int]::TryParse($parts[2], [ref]$null)) {
        $parts[2] = [string]([int]$parts[2] + 1)
        $NewVersion = $parts -join '.'
    } else {
        $NewVersion = '80.0.8'
    }
}
$manifest.version = $NewVersion

if (Test-Path $repairDir) { Remove-Item $repairDir -Recurse -Force }
New-Item -ItemType Directory -Path $repairDir | Out-Null

$manifest | ConvertTo-Json -Depth 30 | Set-Content -Path (Join-Path $repairDir 'manifest.json') -Encoding utf8
foreach ($icon in @('color.png', 'outline.png')) {
    $src = Join-Path $agentDir $icon
    if (Test-Path $src) { Copy-Item $src (Join-Path $repairDir $icon) }
}

if (Test-Path $repairZip) { Remove-Item $repairZip -Force }
Compress-Archive -Path (Join-Path $repairDir '*') -DestinationPath $repairZip -CompressionLevel Optimal

$teamsAppId = if ($TeamsAppId) { $TeamsAppId } else {
    Get-ExistingTeamsAppId -ExternalId $externalId -DisplayNames @($displayName, 'The Scribe', 'Records Agent')
}
if (-not $teamsAppId) {
    throw @"
Catalog app not found for externalId=$externalId ($displayName).
If publish errors showed teamsAppId=..., rerun with:
  pwsh -File Scripts/Repair-FleetAgentCatalogNoCopilot.ps1 -Agent $Agent -TeamsAppId <teamsAppId> -NewVersion $NewVersion
Known The Scribe catalog id from prior deploys: 58c9fa2d-c090-4136-bc44-604a086a195d
"@
}

Write-Host "`n=== Bot-only catalog repair: $displayName ($Agent) ===" -ForegroundColor Cyan
Write-Host "  externalId   : $externalId"
Write-Host "  teamsAppId   : $teamsAppId"
Write-Host "  new version  : $NewVersion"
Write-Host "  repair zip   : $repairZip"
Write-Host "  copilotAgents: removed (bot-only update)" -ForegroundColor Yellow

if (-not $PSCmdlet.ShouldProcess($displayName, 'POST bot-only app definition to tenant catalog')) {
    Write-Host '[DryRun] Would POST bot-only definition.' -ForegroundColor DarkGray
    exit 0
}

$uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$teamsAppId/appDefinitions"
try {
    $null = Invoke-MgGraphRequest -Method POST -Uri $uri -InputFilePath $repairZip -ContentType 'application/zip'
    Write-Host "`n[OK] Catalog updated (bot-only v$NewVersion). Copilot declarative agent removed from this revision." -ForegroundColor Green
    Write-Host "Re-add Copilot later with a passing full ZIP:" -ForegroundColor Gray
    Write-Host "  pwsh -File MSTeamsNotification.Module/Build-AgentManifests.ps1 -Agent $Agent -NewVersion <next>"
    Write-Host "  pwsh -File Scripts/Deploy-TeamsFleetToTenant.ps1 -SkipBuild -CopilotProduction -Agent $Agent"
} catch {
    $detail = Get-GraphErrorDetail -ErrorRecord $_
    Write-Host "`n[FAIL] $detail" -ForegroundColor Red
    Write-Host "`nIf delete is blocked in Teams Admin, remove the app from Setup policies first:" -ForegroundColor Yellow
    Write-Host "  Teams admin > Teams apps > Setup policies > Global > remove $displayName"
    Write-Host "  Teams admin > Teams apps > Manage apps > $displayName > Users and groups > uninstall"
    Write-Host "Bot-only repair avoids delete entirely for most stuck Copilot validation cases."
    exit 1
}
