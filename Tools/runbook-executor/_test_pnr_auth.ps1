$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\..\..\docs\treasury\sovereign-liquidity\scripts\load_pnr_env.ps1" | Out-Null
$url = 'https://pnr.korenet.cloud/api/v1/pnr/go-live/status'

function Test-PnrAuth([string]$Label, [hashtable]$Headers) {
    try {
        $r = Invoke-WebRequest -Uri $url -Headers $Headers -UseBasicParsing -TimeoutSec 20
        $body = $r.Content | ConvertFrom-Json
        Write-Output "$Label status=$($r.StatusCode) state=$($body.state) killSwitch=$($body.killSwitchArmed)"
    } catch {
        $code = $_.Exception.Response.StatusCode.value__
        Write-Output "$Label status=$code"
    }
}

Test-PnrAuth 'SENTINEL_BEARER' @{ Authorization = "Bearer $env:SENTINEL_BEARER" }
Test-PnrAuth 'PNR_PREFLIGHT_TOKEN' @{ Authorization = "Bearer $env:PNR_PREFLIGHT_TOKEN" }
Test-PnrAuth 'CRM_API_KEY' @{ 'X-API-Key' = $env:CRM_API_KEY }
