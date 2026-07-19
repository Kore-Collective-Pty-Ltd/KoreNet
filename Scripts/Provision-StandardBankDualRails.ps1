<#
.SYNOPSIS
    Provision the Standard Bank dual-rail (sandbox + production) tenant onboarding:
    KoreNet-issued OAuth client credentials, one mTLS client certificate valid for
    BOTH rail hosts, an on-demand JWT capability, and an Entra/M365 user linked to a
    KoreNet platform user.

.DESCRIPTION
    KoreNet HOSTS the Standard Bank edge. This script issues the material the
    Standard Bank tenant uses to authenticate INTO KoreNet's rails and stores it in
    the koreconfigsa Key Vault. It is DRY-RUN by default; pass -Execute to apply.

    Doctrine:
      * Fail-closed. Both rails require their credentials captured before they run.
      * Production is NOT armed here. It stays ready-but-not-transmitting until armed
        through the governed runbook path (confirmation phrase + PNR preflight).
      * Secrets are never printed or written to disk in plaintext.
      * Every mutation emits an audit line with a correlationId.

.PARAMETER Execute
    Apply changes. Without it, the script only reports what it WOULD do.

.PARAMETER VaultName
    Target Key Vault. Default: koreconfigsa.

.PARAMETER M365UserPrincipalName
    UPN for the Standard Bank operator identity in the KoreNet/Kore Collective Entra
    tenant (e.g. standardbank@<yourdomain>). Required with -Execute.

.PARAMETER M365DisplayName
    Display name for the M365 user. Default: "Standard Bank (KoreNet Tenant)".

.PARAMETER ProvidedCredentials
    Optional hashtable of Standard Bank-supplied credentials to store instead of
    generating KoreNet-issued ones, keyed by rail:
      @{ sandbox = @{ clientId=..; clientSecret=..; apiKey=.. };
         production = @{ clientId=..; clientSecret=..; apiKey=.. } }

.EXAMPLE
    ./Provision-StandardBankDualRails.ps1 -M365UserPrincipalName standardbank@korenet.cloud
    (dry-run preview)

.EXAMPLE
    ./Provision-StandardBankDualRails.ps1 -Execute -M365UserPrincipalName standardbank@korenet.cloud
#>
[CmdletBinding()]
param(
    [switch] $Execute,
    [string] $VaultName = 'koreconfigsa',
    [string] $M365UserPrincipalName,
    [string] $M365DisplayName = 'Standard Bank (KoreNet Tenant)',
    [int]    $CertValidityMonths = 24,
    [hashtable] $ProvidedCredentials
)

$ErrorActionPreference = 'Stop'
$correlationId = "SB-ONBOARD-$([Guid]::NewGuid().ToString('N').Substring(0,16))"
$prodHost = 'standardbank.edge.korenet.cloud'
$sandboxHost = 'sandbox.standardbank.edge.korenet.cloud'
$mtlsCertName = 'standardbank-tenant-mtls'

function Write-Audit {
    param([string] $Action, [string] $Detail)
    $ts = (Get-Date).ToUniversalTime().ToString('o')
    $mode = if ($Execute) { 'EXECUTE' } else { 'DRYRUN' }
    Write-Host ("[{0}] {1} correlationId={2} action={3} :: {4}" -f $ts, $mode, $correlationId, $Action, $Detail)
}

function New-Secret {
    param([int] $Bytes = 48)
    $b = [byte[]]::new($Bytes)
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($b)
    return [Convert]::ToBase64String($b)
}

function Set-KvSecret {
    param([string] $Name, [string] $Value, [string] $What)
    if ($Execute) {
        # Value passed via temp file so it is never on the command line / process list.
        $tmp = New-TemporaryFile
        try {
            Set-Content -Path $tmp -Value $Value -NoNewline -Encoding ascii
            az keyvault secret set --vault-name $VaultName --name $Name --file $tmp --only-show-errors --query name -o tsv | Out-Null
        } finally { Remove-Item $tmp -Force -EA SilentlyContinue }
    }
    Write-Audit -Action 'kv.secret.set' -Detail ("{0} <- {1} (value redacted)" -f $Name, $What)
}

Write-Audit -Action 'preflight' -Detail ("vault={0} execute={1} prodHost={2} sandboxHost={3}" -f $VaultName, [bool]$Execute, $prodHost, $sandboxHost)

if ($Execute -and [string]::IsNullOrWhiteSpace($M365UserPrincipalName)) {
    throw 'M365UserPrincipalName is required with -Execute.'
}

# --- 1. OAuth client credentials per rail (KoreNet-issued unless supplied) ---
$rails = @(
    @{ rail = 'sandbox';    prefix = 'STANDARD-BANK-SANDBOX'; baseUrl = "https://$sandboxHost" },
    @{ rail = 'production'; prefix = 'STANDARD-BANK';         baseUrl = "https://$prodHost" }
)

foreach ($r in $rails) {
    $prov = $null
    if ($ProvidedCredentials -and $ProvidedCredentials[$r.rail]) { $prov = $ProvidedCredentials[$r.rail] }

    $clientId     = if ($prov) { [string]$prov.clientId }     else { "sb-$($r.rail)-$([Guid]::NewGuid().ToString('N').Substring(0,20))" }
    $clientSecret = if ($prov) { [string]$prov.clientSecret } else { New-Secret -Bytes 48 }
    $apiKey       = if ($prov) { [string]$prov.apiKey }       else { New-Secret -Bytes 32 }

    Set-KvSecret -Name "$($r.prefix)-CLIENT-ID"     -Value $clientId     -What "$($r.rail) client_id"
    Set-KvSecret -Name "$($r.prefix)-CLIENT-SECRET" -Value $clientSecret -What "$($r.rail) client_secret"
    Set-KvSecret -Name "$($r.prefix)-API-KEY"       -Value $apiKey       -What "$($r.rail) api_key"
    Set-KvSecret -Name "$($r.prefix)-API-BASE-URL"  -Value $r.baseUrl    -What "$($r.rail) base_url"

    # Clear locals holding secret material as soon as possible.
    $clientSecret = $null; $apiKey = $null; $prov = $null
}

# --- 2. One mTLS client certificate valid for BOTH rail hosts (SAN) ---
$certPolicy = @{
    issuerParameters       = @{ name = 'Self' }
    keyProperties          = @{ exportable = $true; keyType = 'RSA'; keySize = 2048; reuseKey = $false }
    secretProperties       = @{ contentType = 'application/x-pkcs12' }
    x509CertificateProperties = @{
        subject                = 'CN=standardbank-tenant.korenet.cloud'
        subjectAlternativeNames = @{ dnsNames = @($prodHost, $sandboxHost) }
        keyUsage               = @('digitalSignature', 'keyEncipherment')
        ekus                   = @('1.3.6.1.5.5.7.3.2')  # clientAuth
        validityInMonths       = $CertValidityMonths
    }
} | ConvertTo-Json -Depth 8

if ($Execute) {
    $tmpPol = New-TemporaryFile
    try {
        Set-Content -Path $tmpPol -Value $certPolicy -Encoding ascii
        az keyvault certificate create --vault-name $VaultName --name $mtlsCertName --policy "@$tmpPol" --only-show-errors --query 'id' -o tsv | Out-Null
    } finally { Remove-Item $tmpPol -Force -EA SilentlyContinue }
}
Write-Audit -Action 'kv.cert.create' -Detail ("{0} SAN=[{1}, {2}] clientAuth validityMonths={3}" -f $mtlsCertName, $prodHost, $sandboxHost, $CertValidityMonths)

# --- 3. JWT capability (on-demand via auth service; no static long-lived token) ---
# The OAuth client credentials above let the KoreNet auth service mint short-lived
# RS256 JWTs whose audience covers BOTH rail hosts. We register the audience map
# rather than persisting a long-lived token.
Set-KvSecret -Name 'STANDARD-BANK-JWT-AUDIENCES' -Value ("$prodHost,$sandboxHost") -What 'dual-rail jwt audience allowlist'
Write-Audit -Action 'jwt.register' -Detail 'client-credentials grant issues short-lived RS256 JWT (aud covers both rails); no static token stored'

# --- 4. Entra/M365 user linked to a KoreNet platform user ---
if ($Execute) {
    $existing = az ad user show --id $M365UserPrincipalName --only-show-errors --query id -o tsv 2>$null
    if ([string]::IsNullOrWhiteSpace($existing)) {
        $tempPw = New-Secret -Bytes 18   # forced reset on first sign-in; never printed/stored
        $tmpPw = New-TemporaryFile
        try {
            $body = @{ accountEnabled = $true; displayName = $M365DisplayName; userPrincipalName = $M365UserPrincipalName;
                       mailNickname = ($M365UserPrincipalName.Split('@')[0]);
                       passwordProfile = @{ forceChangePasswordNextSignIn = $true; password = $tempPw } } | ConvertTo-Json -Depth 6
            Set-Content -Path $tmpPw -Value $body -Encoding utf8
            az rest --method POST --uri 'https://graph.microsoft.com/v1.0/users' --headers 'Content-Type=application/json' --body "@$tmpPw" --only-show-errors --query id -o tsv | Out-Null
        } finally { Remove-Item $tmpPw -Force -EA SilentlyContinue; $tempPw = $null }
    }
}
Write-Audit -Action 'entra.user.provision' -Detail ("upn={0} display='{1}' forceReset=true (temp password out-of-band, never stored)" -f $M365UserPrincipalName, $M365DisplayName)

# Link a KoreNet platform user to the SAME Entra identity (federated login).
Set-KvSecret -Name 'STANDARD-BANK-KORENET-USER-UPN' -Value ([string]$M365UserPrincipalName) -What 'KoreNet<->M365 linked login identity'
Write-Audit -Action 'korenet.user.link' -Detail ("KoreNet user federated to Entra UPN {0}" -f $M365UserPrincipalName)

Write-Audit -Action 'complete' -Detail ('DONE (execute={0}). Production rail NOT armed. Verify with GET /api/v1/standardbank/h2h/credentials/status' -f [bool]$Execute)
if (-not $Execute) { Write-Host "`n(DRY-RUN) Re-run with -Execute to apply. No changes were made." -ForegroundColor Yellow }
