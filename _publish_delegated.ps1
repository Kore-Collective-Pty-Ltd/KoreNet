#Requires -Version 7
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'

$ZIP    = 'C:\Code\_fleetgen\MSTeamsNotification.Module\TeamsAgentManifests\production_zips\bob-the-builder-copilot-manifest-v90015.0.0.zip'
$SHA    = '2f108ecd36c6b4d40aeffac239a5c991c36783c7f2eaff3868c9e35d1316099e'
$APPID  = 'd25f6322-3790-4391-9488-02e681d9118a'
$EXT    = '8c8a3bd1-bb93-45a6-a495-380783e62b49'
$corr   = '884488a2-4805-4244-a999-eb9f917c6b8e'   # same correlationId as the runbook attempt

# Integrity gate: the bytes uploaded must be the artifact the runbook validated.
$actual = (Get-FileHash -Path $ZIP -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $SHA) { throw "ABORT: ZIP digest $actual does not match validated $SHA" }
$bytes = [System.IO.File]::ReadAllBytes($ZIP)
Write-Host "  digest verified : $actual"
Write-Host "  bytes           : $($bytes.Length)"
Write-Host "  correlationId   : $corr"

$uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$APPID/appDefinitions?@microsoft.graph.requireReview=false"
Write-Host "`n  POST $uri"
try {
    $resp = Invoke-MgGraphRequest -Method POST -Uri $uri -Body $bytes -ContentType 'application/zip' -EA Stop
    Write-Host "  -> accepted. version=$($resp.version) state=$($resp.publishingState) id=$($resp.id)"
} catch {
    Write-Host "  -> FAILED: $($_.Exception.Message)"
    if ($_.ErrorDetails) { Write-Host "     $($_.ErrorDetails.Message.Substring(0,[Math]::Min(600,$_.ErrorDetails.Message.Length)))" }
    throw
}

Write-Host "`n  === catalog state after publish ==="
$r = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=externalId eq '$EXT'&`$expand=appDefinitions"
$r.value[0].appDefinitions | Sort-Object version | ForEach-Object {
    '    v{0,-12} state={1}' -f $_.version, $_.publishingState
}
