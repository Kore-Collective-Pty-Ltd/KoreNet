#Requires -Version 7
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'

$ZIP   = 'C:\Code\_fleetgen\MSTeamsNotification.Module\TeamsAgentManifests\production_zips\bob-the-builder-copilot-manifest-v90015.0.0.zip'
$SHA   = '2f108ecd36c6b4d40aeffac239a5c991c36783c7f2eaff3868c9e35d1316099e'
$APPID = 'd25f6322-3790-4391-9488-02e681d9118a'
$EXT   = '8c8a3bd1-bb93-45a6-a495-380783e62b49'

Import-Module Microsoft.Graph.Authentication -EA Stop
Connect-MgGraph -TenantId 'c44685be-fd01-4433-a3b6-c46d3e11b82c' -Scopes 'AppCatalog.ReadWrite.All' -NoWelcome -EA Stop
$ctx = Get-MgContext
Write-Host "  connected as : $($ctx.Account)  ($($ctx.AuthType))"

$actual = (Get-FileHash -Path $ZIP -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $SHA) { throw "ABORT: digest $actual != validated $SHA" }
Write-Host "  digest verified: $actual"

Write-Host "`n  === catalog BEFORE ==="
$r = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=externalId eq '$EXT'&`$expand=appDefinitions"
$r.value[0].appDefinitions | Sort-Object version | ForEach-Object { '    v{0,-12} {1}' -f $_.version, $_.publishingState }

$uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$APPID/appDefinitions?@microsoft.graph.requireReview=false"
Write-Host "`n  POST appDefinitions ..."
$ok = $false
try {
    $resp = Invoke-MgGraphRequest -Method POST -Uri $uri -InputFilePath $ZIP -ContentType 'application/zip' -EA Stop
    Write-Host "  ACCEPTED  version=$($resp.version)  state=$($resp.publishingState)"
    $ok = $true
} catch {
    Write-Host "  FAILED: $($_.Exception.Message)"
    if ($_.ErrorDetails -and $_.ErrorDetails.Message) {
        $m = [string]$_.ErrorDetails.Message
        Write-Host "  detail: $($m.Substring(0, [Math]::Min(700, $m.Length)))"
    }
}

Write-Host "`n  === catalog AFTER ==="
$r2 = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=externalId eq '$EXT'&`$expand=appDefinitions"
$r2.value[0].appDefinitions | Sort-Object version | ForEach-Object { '    v{0,-12} {1}' -f $_.version, $_.publishingState }
Write-Host "`n  publish succeeded: $ok"
