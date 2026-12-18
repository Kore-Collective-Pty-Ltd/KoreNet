<#
.SYNOPSIS
  Create a least-privilege AUDITOR (read-only) service account on the KoreNet API
  and emit its api_key + access token, for use as the MCP read credential
  (KORENET_API_JWT).

.DESCRIPTION
  The AUDITOR role grants COMPLIANCE_READ, SETTLEMENT_READ, AUDIT_READ/EXPORT,
  MONITOR_READ, DASHBOARD_READ — and CANNOT execute payments (no
  SETTLEMENT_EXECUTE / PAYMENT_CREATE / PAYMENT_INITIATE / PAYMENT_CANCEL).

  This script:
    1. Logs in as an existing ADMIN (user:manage) — admin password is typed
       directly into the terminal as a SecureString; it is never logged.
    2. Creates a new AUDITOR service account with an auto-generated strong
       password (no human needs to know it).
    3. Logs in as the new AUDITOR account and prints its access_token + api_key.

  The KoreNet API ingress requires mutual TLS, so a client certificate is
  required (-ClientCertPfx or -ClientCertPem + -ClientKeyPem).

.NOTES
  Requires PowerShell 7+ (uses -Certificate / -SkipCertificateCheck and PEM helpers).
#>
[CmdletBinding()]
param(
    [string]$ApiBase = 'https://api.korenet.cloud',
    [string]$AdminUsername = 'admin',
    [string]$AuditorUsername = 'svc-mcp-auditor',
    [string]$AuditorEmail = 'svc-mcp-auditor@korenet.cloud',

    # mTLS client certificate. Provide EITHER a PFX path OR separate PEM cert+key.
    [string]$ClientCertPfx,
    [string]$ClientCertPem,
    [string]$ClientKeyPem
)

$ErrorActionPreference = 'Stop'

if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'This script requires PowerShell 7+ (for mTLS -Certificate support).'
}

# --- Build the mTLS client certificate -------------------------------------
$clientCert = $null
if ($ClientCertPfx) {
    $pfxPwd = Read-Host -AsSecureString "Client cert PFX password (leave blank if none)"
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($pfxPwd)
    try { $pfxPlain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    $clientCert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new($ClientCertPfx, $pfxPlain)
}
elseif ($ClientCertPem -and $ClientKeyPem) {
    # CreateFromPemFile yields an ephemeral key set that Windows' TLS (Schannel)
    # cannot use for client auth ("Authentication failed"). Round-trip through a
    # PFX export/import so the private key becomes usable for the mTLS handshake.
    $pemCert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::CreateFromPemFile($ClientCertPem, $ClientKeyPem)
    $pfxBytes = $pemCert.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Pfx)
    $clientCert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new(
        $pfxBytes, '',
        [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::Exportable
    )
    $pemCert.Dispose()
}
else {
    throw 'Provide mTLS client cert via -ClientCertPfx OR -ClientCertPem + -ClientKeyPem.'
}

function Invoke-KoreApi {
    param(
        [string]$Method,
        [string]$Path,
        [hashtable]$Body,
        [string]$BearerToken
    )
    $headers = @{ Accept = 'application/json' }
    if ($BearerToken) { $headers['Authorization'] = "Bearer $BearerToken" }
    $params = @{
        Method      = $Method
        Uri         = "$ApiBase$Path"
        Headers     = $headers
        Certificate = $clientCert
        # The ingress cert is trusted; the API host cert may be internal — allow override:
        SkipCertificateCheck = $true
    }
    if ($Body) {
        $params['Body'] = ($Body | ConvertTo-Json -Depth 6)
        $params['ContentType'] = 'application/json'
    }
    return Invoke-RestMethod @params
}

# --- 1. Admin login (password from env if present, else typed directly) -----
if ($env:KORENET_ADMIN_PASSWORD) {
    Write-Host "Using admin password from `$env:KORENET_ADMIN_PASSWORD (sourced from cluster secret)." -ForegroundColor Cyan
    $adminPwd = $env:KORENET_ADMIN_PASSWORD
}
else {
    Write-Host "Admin login for '$AdminUsername' — type the password into the terminal." -ForegroundColor Cyan
    $adminPwdSecure = Read-Host -AsSecureString "Password for $AdminUsername"
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($adminPwdSecure)
    try { $adminPwd = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

$adminLogin = Invoke-KoreApi -Method 'POST' -Path '/api/v1/auth/login' -Body @{
    username = $AdminUsername
    password = $adminPwd
}
$adminPwd = $null
$adminToken = $adminLogin.access_token
if (-not $adminToken) { throw 'Admin login did not return an access_token.' }
Write-Host "Admin authenticated (role=$($adminLogin.user.role))." -ForegroundColor Green

# --- 2. Generate a strong auditor password & create the AUDITOR account ----
$bytes = [byte[]]::new(24)
[System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
$auditorPwd = [Convert]::ToBase64String($bytes) + '!Aa9'

try {
    $created = Invoke-KoreApi -Method 'POST' -Path '/api/v1/auth/users' -BearerToken $adminToken -Body @{
        username = $AuditorUsername
        password = $auditorPwd
        email    = $AuditorEmail
        role     = 'AUDITOR'
    }
    Write-Host "Created AUDITOR service account '$AuditorUsername' (user_id=$($created.user_id))." -ForegroundColor Green
}
catch {
    if ($_.Exception.Response.StatusCode.value__ -eq 400 -and $_.ErrorDetails.Message -match 'already exists') {
        Write-Host "AUDITOR account '$AuditorUsername' already exists — re-using it. (If you don't have its password, deactivate and recreate.)" -ForegroundColor Yellow
    }
    else { throw }
}

# --- 3. Login as the AUDITOR account to mint its token ---------------------
$auditorLogin = Invoke-KoreApi -Method 'POST' -Path '/api/v1/auth/login' -Body @{
    username = $AuditorUsername
    password = $auditorPwd
}
$auditorToken = $auditorLogin.access_token
$auditorApiKey = $auditorLogin.user.api_key

Write-Host ''
Write-Host '================ AUDITOR READ-ONLY SERVICE CREDENTIAL ================' -ForegroundColor Cyan
Write-Host "role        : $($auditorLogin.user.role)"
Write-Host "permissions : compliance:read settlement:read audit:read monitor:read dashboard:read (NO payment/execute)"
Write-Host "username    : $AuditorUsername"
Write-Host "api_key     : $auditorApiKey"
Write-Host "access_token: $auditorToken"
Write-Host '======================================================================' -ForegroundColor Cyan
Write-Host ''
Write-Host 'Next: store the access_token (or api_key) in a Kubernetes secret and reference it as' -ForegroundColor Yellow
Write-Host 'KORENET_API_JWT on mcp-korenet / mcp-settlement / mcp-ull. Tell the assistant the secret name' -ForegroundColor Yellow
Write-Host 'and it will wire it in. Do NOT paste the token into chat.' -ForegroundColor Yellow
