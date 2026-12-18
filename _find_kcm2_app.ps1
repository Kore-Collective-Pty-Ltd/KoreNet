#Requires -Version 7
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'

Import-Module Microsoft.Graph.Authentication -EA Stop
Connect-MgGraph -TenantId 'c44685be-fd01-4433-a3b6-c46d3e11b82c' `
    -Scopes 'Application.Read.All','AppCatalog.ReadWrite.All' -NoWelcome -EA Stop | Out-Null
Write-Host "  connected: $((Get-MgContext).Account)"

$all = @()
$uri = "https://graph.microsoft.com/v1.0/applications?`$select=id,appId,displayName,web,spa,publicClient&`$top=999"
do {
    $r = Invoke-MgGraphRequest -Method GET -Uri $uri
    $all += $r.value
    $uri = $r.'@odata.nextLink'
} while ($uri)

Write-Host "  total app registrations: $($all.Count)"

$hits = $all | Where-Object { "$($_.displayName)" -match '(?i)kcm' }
Write-Host "`n  === registrations matching 'kcm' ===  ($($hits.Count))"
foreach ($a in $hits) {
    $web = @(); $spa = @(); $pub = @()
    if ($a.web) { $web = @($a.web.redirectUris) }
    if ($a.spa) { $spa = @($a.spa.redirectUris) }
    if ($a.publicClient) { $pub = @($a.publicClient.redirectUris) }
    $total = $web.Count + $spa.Count + $pub.Count
    Write-Host ("`n  {0}" -f $a.displayName)
    Write-Host ("     appId        : {0}" -f $a.appId)
    Write-Host ("     objectId     : {0}" -f $a.id)
    Write-Host ("     redirectUris : {0} total   <-- 0 means AADSTS500113" -f $total)
    if ($web.Count) { Write-Host "       web:"; $web | ForEach-Object { Write-Host "         $_" } }
    if ($spa.Count) { Write-Host "       spa:"; $spa | ForEach-Object { Write-Host "         $_" } }
    if ($pub.Count) { Write-Host "       publicClient:"; $pub | ForEach-Object { Write-Host "         $_" } }
}

if (-not $hits) {
    Write-Host "`n  no 'kcm' match - showing apps with ZERO redirect URIs (candidates for AADSTS500113):"
    $all | Where-Object {
        $w = if ($_.web) { @($_.web.redirectUris).Count } else { 0 }
        $s = if ($_.spa) { @($_.spa.redirectUris).Count } else { 0 }
        $p = if ($_.publicClient) { @($_.publicClient.redirectUris).Count } else { 0 }
        ($w + $s + $p) -eq 0
    } | Select-Object -First 25 | ForEach-Object { Write-Host ("    {0,-52} {1}" -f $_.displayName, $_.appId) }
}
