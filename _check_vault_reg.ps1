#Requires -Version 7
Set-StrictMode -Version 2
$ErrorActionPreference = 'Continue'

$REF = '5b2601d7-1ef0-48c9-963c-c8d2a69d21ee'   # shared ApiKeyPluginVault reference_id
$BOB = '8c8a3bd1-bb93-45a6-a495-380783e62b49'   # Bob's Teams manifest id
$BENJII = '0f9e7c3a-5b1d-4e28-9a6f-2c8d4b7e1a35'

$env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
Write-Host "  reading Teams Dev Portal apiSecretRegistration $REF"
$tok = az account get-access-token --resource "https://dev.teams.microsoft.com" --query accessToken -o tsv --only-show-errors 2>$null
if (-not $tok) { Write-Host "  could not acquire a dev.teams.microsoft.com token"; exit }
Write-Host "  token acquired (len=$($tok.Length))"

foreach ($u in @(
    "https://dev.teams.microsoft.com/api/v1.0/apiSecretRegistrations/$REF",
    "https://dev.teams.microsoft.com/api/v1.0/apiSecretRegistrations"
)) {
    try {
        $r = Invoke-WebRequest -Uri $u -Headers @{ Authorization = "Bearer $tok" } -Method GET -TimeoutSec 25 -EA Stop
        Write-Host "`n  GET $u -> $($r.StatusCode)"
        $j = $r.Content | ConvertFrom-Json
        $j | ConvertTo-Json -Depth 6 | Select-Object -First 40
    } catch {
        $code = if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { 'ERR' }
        Write-Host "  GET $u -> $code  $($_.Exception.Message.Split([char]10)[0])"
    }
}

Write-Host "`n  === which app id does the shared vault ref belong to? ==="
Write-Host "    ref 5b2601d7 was benjii-prime's COMMITTED reference_id (per repo memory)"
Write-Host "    benjii-prime manifest id : $BENJII"
Write-Host "    bob manifest id          : $BOB"
Write-Host "    a Dev Portal apiSecretRegistration scopes to ONE specificAppId OR AnyApp"
