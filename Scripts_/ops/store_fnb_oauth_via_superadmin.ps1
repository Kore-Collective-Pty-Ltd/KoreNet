#Requires -Version 7.0
<#
.SYNOPSIS
  Store FNB OAuth credentials via superadmin JWT (bryan@korenet.cloud / fnb_superadmin + credit_authority).

.PARAMETER ClientId / ClientSecret
  FNB Integration Channel OAuth credentials. Prompted if omitted.

.PARAMETER ApiBase
  KoreNet API base (default: in-cluster URL via port-forward http://127.0.0.1:28084).

.PARAMETER AfterStore
  Run ensure_fnb_api_oauth.ps1 -SetKorenetSecrets using same values (pod env without waiting for CSI).
#>
[CmdletBinding()]
param(
    [string] $ClientId,
    [string] $ClientSecret,
    [string] $BaseUrl = "https://api.fnbconnect.co.za",
    [string] $ApiBase = "http://127.0.0.1:28084",
    [string] $OperatorEmail = "bryan@korenet.cloud",
    [switch] $AfterStore,
    [switch] $VerifyOnly
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

function Get-ClusterJwtSecret {
    $raw = kubectl get secret korenet-secrets -n korenet -o jsonpath='{.data.JWT__SecretKey}' 2>$null
    if (-not $raw) { throw "Could not read JWT__SecretKey from korenet-secrets" }
    return [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($raw))
}

function New-SuperadminJwt {
    $secret = Get-ClusterJwtSecret
    $env:KORENET_JWT_SECRET = $secret
    $env:JWT_SECRET = $secret
    $py = Join-Path $RepoRoot "generate_superadmin_jwt_token.py"
    $token = (python $py 2>$null | Select-Object -First 1).Trim()
    if ([string]::IsNullOrWhiteSpace($token) -or $token.Length -lt 40) {
        throw "Failed to generate superadmin JWT"
    }
    return $token.Trim()
}

if ($VerifyOnly) {
    $jwt = New-SuperadminJwt
    $uri = "$($ApiBase.TrimEnd('/'))/api/v1/fnb/portal/credentials/status"
    $resp = Invoke-RestMethod -Uri $uri -Headers @{ Authorization = "Bearer $jwt" } -Method Get
    $resp | ConvertTo-Json -Depth 6
    exit 0
}

if ([string]::IsNullOrWhiteSpace($ClientId)) {
    $ClientId = Read-Host "FNB client_id"
}
if ([string]::IsNullOrWhiteSpace($ClientSecret)) {
    $sec = Read-Host "FNB client_secret" -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
    try { $ClientSecret = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

$jwt = New-SuperadminJwt
$body = @{
    clientId = $ClientId.Trim()
    clientSecret = $ClientSecret.Trim()
    baseUrl = $BaseUrl.Trim().TrimEnd('/')
    confirmationPhrase = "CONFIRM FNB PORTAL CREDENTIALS"
    correlationId = "FNB-OAUTH-BRYAN-$(Get-Date -Format 'yyyyMMddHHmmss')"
} | ConvertTo-Json

$uri = "$($ApiBase.TrimEnd('/'))/api/v1/fnb/portal/credentials"
Write-Host "POST $uri (superadmin: $OperatorEmail, roles: fnb_superadmin, credit_authority)"
$resp = Invoke-RestMethod -Uri $uri -Method Post -Headers @{
    Authorization = "Bearer $jwt"
    "Content-Type" = "application/json"
} -Body $body

$resp | ConvertTo-Json -Depth 6
if (-not $resp.success) {
    throw "FNB portal credential store failed: $($resp.message)"
}

Write-Host "Stored in Key Vault. Restart API or run -AfterStore to patch korenet-secrets."

if ($AfterStore) {
    & (Join-Path $PSScriptRoot "ensure_fnb_api_oauth.ps1") -SetKorenetSecrets -ClientId $ClientId -ClientSecret $ClientSecret
}
