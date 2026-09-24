#Requires -Version 7.0
<#
.SYNOPSIS
  Ensure every fleet agent's tenant catalog entry is at the current package version.

.DESCRIPTION
  For each production ZIP (v90.0.0):
    1. Resolve tenant catalog app by externalId (botId)
    2. Try POST appDefinitions (in-place update)
    3. If the entry rejects updates (stale/corrupt MOS state -> 400 Workload Unknown),
       DELETE the stale entry and POST a fresh publish (externalId preserved)
    4. If no entry exists, publish fresh
  Requires delegated AppCatalog.ReadWrite.All (Connect-MgGraph -ContextScope CurrentUser).

.EXAMPLE
  pwsh -File Scripts/Repair-FleetCatalogPublish.ps1
  pwsh -File Scripts/Repair-FleetCatalogPublish.ps1 -Version 90.0.0 -Agents admiral-togo
#>
[CmdletBinding()]
param(
    [string]$Version = '90.0.0',
    [string[]]$Agents = @()
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$zipDir = Join-Path $root 'MSTeamsNotification.Module/TeamsAgentManifests/production_zips'
$registryPath = Join-Path $root 'MSTeamsNotification.Module/fleet-registry.json'

Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
$ctx = Get-MgContext -ErrorAction SilentlyContinue
if (-not $ctx) { throw 'No Graph session. Run: Connect-MgGraph -Scopes AppCatalog.ReadWrite.All -ContextScope CurrentUser' }
Write-Host "Graph account: $($ctx.Account)"

$registry = Get-Content $registryPath -Raw -Encoding utf8 | ConvertFrom-Json
$fleet = @($registry.agents)
if ($Agents.Count -gt 0) { $fleet = @($fleet | Where-Object { $Agents -contains $_.folder }) }

# Index org catalog by externalId
$catalog = @{}
$next = 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?$filter=distributionMethod eq ''organization''&$expand=appDefinitions'
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    foreach ($app in @($page.value)) {
        if ($app.externalId -and -not $catalog.ContainsKey($app.externalId)) { $catalog[$app.externalId] = $app }
    }
    $next = $page.'@odata.nextLink'
}
Write-Host "Catalog: $($catalog.Count) org apps indexed`n"

function Invoke-ZipPublish {
    param([string]$Uri, [string]$ZipPath)
    $bytes = [IO.File]::ReadAllBytes($ZipPath)
    Invoke-MgGraphRequest -Method POST -Uri $Uri -Body $bytes -ContentType 'application/zip'
}

$updated = 0; $recreated = 0; $created = 0; $failed = 0; $current = 0
foreach ($agent in ($fleet | Sort-Object shortName)) {
    $botId = [string]$agent.botId
    $name = [string]$agent.shortName
    $zip = Join-Path $zipDir "$($agent.folder)-copilot-manifest-v$Version.zip"
    if (-not (Test-Path $zip)) { Write-Host "  [NOZIP  ] $name"; $failed++; continue }

    $app = $catalog[$botId]
    try {
        if ($app) {
            $ver = @($app.appDefinitions | ForEach-Object { $_.version }) | Sort-Object -Descending | Select-Object -First 1
            if ($ver -eq $Version) { $current++; Write-Host "  [current] $name ($Version)"; continue }
            try {
                Invoke-ZipPublish -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)/appDefinitions" -ZipPath $zip | Out-Null
                $updated++; Write-Host "  [updated] $name $ver -> $Version" -ForegroundColor Green
            } catch {
                # Stale/corrupt entry: delete + fresh publish (externalId preserved in manifest)
                Write-Host "  [stale  ] $name update rejected -> delete + republish" -ForegroundColor Yellow
                Invoke-MgGraphRequest -Method DELETE -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)" | Out-Null
                Start-Sleep 3
                Invoke-ZipPublish -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' -ZipPath $zip | Out-Null
                $recreated++; Write-Host "  [recreat] $name republished at $Version" -ForegroundColor Green
            }
        } else {
            Invoke-ZipPublish -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' -ZipPath $zip | Out-Null
            $created++; Write-Host "  [created] $name published at $Version" -ForegroundColor Green
        }
    } catch {
        $failed++
        $msg = $_.Exception.Message
        Write-Host "  [FAIL   ] $name :: $($msg.Substring(0,[Math]::Min(160,$msg.Length)))" -ForegroundColor Red
    }
}

Write-Host "`nSummary: current=$current updated=$updated recreated=$recreated created=$created failed=$failed total=$($fleet.Count)"
exit ($failed -gt 0 ? 1 : 0)
