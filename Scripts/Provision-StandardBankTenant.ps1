<#
.SYNOPSIS
    Provision the Standard Bank 3-rail tenant onboarding on KoreNet:
    sandbox + production tenant rails + the H2H (ISO 20022 / SWIFT) payment rail,
    KoreNet-issued OAuth credentials per rail, one mTLS client certificate valid for
    all rail hosts, on-demand JWT (audiences cover all rails), and two users:
      * a Standard Bank service/integration identity, and
      * Phemelo Ntsimane (person) with a Microsoft 365 Copilot license, Standard
        Bank-side permissions, and membership of the KoreNet Docs team.
    Also builds a per-user welcome-pack ZIP.

.DESCRIPTION
    KoreNet HOSTS the Standard Bank tenant. This script issues the material the
    Standard Bank tenant uses to authenticate INTO KoreNet's rails and stores it in
    the koreconfigsa Key Vault. It is DRY-RUN by default; pass -Execute to apply.

    Doctrine (non-negotiable):
      * Fail-closed. Every rail requires its credentials captured before it runs.
      * SANDBOX may be armed here (non-production, safe).
      * PRODUCTION and H2H money rails are Tier-2 and are NEVER armed by this script.
        Arming them is done ONLY through the governed runbook path
        (CONFIRM RUNBOOK EXECUTION + PNR preflight + sovereign authority).
      * Secrets are never printed. The initial M365 password is supplied at run time,
        forces a change on first sign-in, and is written only into the (uncommitted)
        welcome-pack ZIP for out-of-band delivery.
      * Every mutation emits an audit line with a correlationId.

.PARAMETER Execute
    Apply changes. Without it the script only reports what it WOULD do.

.PARAMETER VaultName
    Target Key Vault. Default: koreconfigsa.

.PARAMETER ServiceUserPrincipalName
    UPN for the Standard Bank service/integration identity in the KoreNet Entra
    tenant (e.g. standardbank@<yourdomain>). Required with -Execute.

.PARAMETER PhemeloUserPrincipalName
    UPN for Phemelo Ntsimane (e.g. phemelo.ntsimane@<yourdomain>). Required with -Execute.

.PARAMETER InitialM365Password
    Temporary initial password for BOTH M365 users. Forced change on first sign-in.
    Required with -Execute. NEVER hardcode this in a committed file — pass at runtime.

.PARAMETER SbSecurityGroupId
    Object id of the Standard Bank operators security group (grants SB-side
    permissions). If omitted the script reports the intended assignment only.

.PARAMETER DocsTeamId
    Object id (group id) of the "KoreNet Docs" team. Phemelo is added as a member.
    If omitted the script attempts to resolve a group named "KoreNet Docs".

.PARAMETER CopilotSkuPartNumber
    License SKU part number for Microsoft 365 Copilot. Default: Microsoft_365_Copilot.

.PARAMETER OutputDir
    Where welcome-pack ZIPs are written. Default: ./_out/standardbank-welcome.

.EXAMPLE
    ./Provision-StandardBankTenant.ps1 -ServiceUserPrincipalName standardbank@korenet.cloud -PhemeloUserPrincipalName phemelo.ntsimane@korenet.cloud
    (dry-run preview)

.EXAMPLE
    ./Provision-StandardBankTenant.ps1 -Execute -ServiceUserPrincipalName standardbank@korenet.cloud -PhemeloUserPrincipalName phemelo.ntsimane@korenet.cloud -InitialM365Password '<supplied-at-runtime>'
#>
[CmdletBinding()]
param(
    [switch] $Execute,
    [string] $VaultName = 'koreconfigsa',
    [string] $ServiceUserPrincipalName,
    [string] $PhemeloUserPrincipalName,
    [string] $InitialM365Password,
    [string] $SbSecurityGroupId,
    [string] $DocsTeamId,
    [string] $CopilotSkuPartNumber = 'Microsoft_365_Copilot',
    [int]    $CertValidityMonths = 24,
    [string] $OutputDir = './_out/standardbank-welcome',
    [hashtable] $ProvidedCredentials
)

$ErrorActionPreference = 'Stop'
$correlationId = "SB-ONBOARD-$([Guid]::NewGuid().ToString('N').Substring(0,16))"
$prodHost = 'standardbank.bank.korenet.cloud'
$sandboxHost = 'sandbox.standardbank.bank.korenet.cloud'
# The H2H payment rail is exposed on the production tenant host, so the SAN set is
# {prodHost, sandboxHost}; H2H reuses prodHost.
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
        $tmp = New-TemporaryFile
        try {
            Set-Content -Path $tmp -Value $Value -NoNewline -Encoding ascii
            az keyvault secret set --vault-name $VaultName --name $Name --file $tmp --only-show-errors --query name -o tsv | Out-Null
        } finally { Remove-Item $tmp -Force -EA SilentlyContinue }
    }
    Write-Audit -Action 'kv.secret.set' -Detail ("{0} <- {1} (value redacted)" -f $Name, $What)
}

function New-M365User {
    param([string] $Upn, [string] $DisplayName, [string] $Password)
    $userId = $null
    if ($Execute) {
        $userId = az ad user show --id $Upn --only-show-errors --query id -o tsv 2>$null
        if ([string]::IsNullOrWhiteSpace($userId)) {
            $tmpBody = New-TemporaryFile
            try {
                $body = @{
                    accountEnabled    = $true
                    displayName       = $DisplayName
                    userPrincipalName = $Upn
                    mailNickname      = ($Upn.Split('@')[0])
                    passwordProfile   = @{ forceChangePasswordNextSignIn = $true; password = $Password }
                } | ConvertTo-Json -Depth 6
                Set-Content -Path $tmpBody -Value $body -Encoding utf8
                $userId = az rest --method POST --uri 'https://graph.microsoft.com/v1.0/users' --headers 'Content-Type=application/json' --body "@$tmpBody" --only-show-errors --query id -o tsv
            } finally { Remove-Item $tmpBody -Force -EA SilentlyContinue }
        }
    }
    Write-Audit -Action 'entra.user.provision' -Detail ("upn={0} display='{1}' forceReset=true (temp pw out-of-band)" -f $Upn, $DisplayName)
    return $userId
}

function Add-GroupMember {
    param([string] $GroupId, [string] $UserId, [string] $What)
    if ([string]::IsNullOrWhiteSpace($GroupId)) { Write-Audit -Action 'group.member.skip' -Detail "$What (no group id supplied - assign manually)"; return }
    if ($Execute -and $UserId) {
        $tmp = New-TemporaryFile
        try {
            $body = @{ '@odata.id' = "https://graph.microsoft.com/v1.0/directoryObjects/$UserId" } | ConvertTo-Json
            Set-Content -Path $tmp -Value $body -Encoding utf8
            az rest --method POST --uri "https://graph.microsoft.com/v1.0/groups/$GroupId/members/`$ref" --headers 'Content-Type=application/json' --body "@$tmp" --only-show-errors 2>$null | Out-Null
        } finally { Remove-Item $tmp -Force -EA SilentlyContinue }
    }
    Write-Audit -Action 'group.member.add' -Detail ("{0} group={1}" -f $What, $GroupId)
}

Write-Audit -Action 'preflight' -Detail ("vault={0} execute={1} rails=[sandbox,production,h2h] hosts=[{2},{3}]" -f $VaultName, [bool]$Execute, $prodHost, $sandboxHost)

if ($Execute) {
    foreach ($p in @{ ServiceUserPrincipalName = $ServiceUserPrincipalName; PhemeloUserPrincipalName = $PhemeloUserPrincipalName; InitialM365Password = $InitialM365Password }.GetEnumerator()) {
        if ([string]::IsNullOrWhiteSpace($p.Value)) { throw "$($p.Key) is required with -Execute." }
    }
}

# --- 1. OAuth client credentials per rail (KoreNet-issued unless supplied) ---
$rails = @(
    @{ rail = 'sandbox';    prefix = 'STANDARD-BANK-SANDBOX'; baseUrl = "https://$sandboxHost";      arm = $true  },
    @{ rail = 'production'; prefix = 'STANDARD-BANK';         baseUrl = "https://$prodHost";         arm = $false },
    @{ rail = 'h2h';        prefix = 'STANDARD-BANK-H2H';     baseUrl = "https://$prodHost/api/v1/standardbank/h2h"; arm = $false }
)

foreach ($r in $rails) {
    $prov = if ($ProvidedCredentials -and $ProvidedCredentials[$r.rail]) { $ProvidedCredentials[$r.rail] } else { $null }
    $clientId     = if ($prov) { [string]$prov.clientId }     else { "sb-$($r.rail)-$([Guid]::NewGuid().ToString('N').Substring(0,20))" }
    $clientSecret = if ($prov) { [string]$prov.clientSecret } else { New-Secret -Bytes 48 }
    $apiKey       = if ($prov) { [string]$prov.apiKey }       else { New-Secret -Bytes 32 }

    Set-KvSecret -Name "$($r.prefix)-CLIENT-ID"     -Value $clientId     -What "$($r.rail) client_id"
    Set-KvSecret -Name "$($r.prefix)-CLIENT-SECRET" -Value $clientSecret -What "$($r.rail) client_secret"
    Set-KvSecret -Name "$($r.prefix)-API-KEY"       -Value $apiKey       -What "$($r.rail) api_key"
    Set-KvSecret -Name "$($r.prefix)-API-BASE-URL"  -Value $r.baseUrl    -What "$($r.rail) base_url"

    # Arming: sandbox may be armed here; production + h2h are Tier-2 and left DISARMED.
    if ($r.arm) {
        Set-KvSecret -Name "$($r.prefix)-ARMED" -Value 'true' -What "$($r.rail) armed (non-production)"
    } else {
        Set-KvSecret -Name "$($r.prefix)-ARMED" -Value 'false' -What "$($r.rail) DISARMED (arm only via governed runbook + PNR preflight)"
        Write-Audit -Action 'arm.blocked' -Detail "$($r.rail) rail NOT armed - Tier-2 money rail requires CONFIRM RUNBOOK EXECUTION + PNR preflight"
    }
    $clientSecret = $null; $apiKey = $null; $prov = $null
}

# --- 2. One mTLS client certificate valid for all rail hosts (SAN) ---
$certPolicy = @{
    issuerParameters          = @{ name = 'Self' }
    keyProperties             = @{ exportable = $true; keyType = 'RSA'; keySize = 2048; reuseKey = $false }
    secretProperties          = @{ contentType = 'application/x-pkcs12' }
    x509CertificateProperties = @{
        subject                 = 'CN=standardbank-tenant.korenet.cloud'
        subjectAlternativeNames = @{ dnsNames = @($prodHost, $sandboxHost) }
        keyUsage                = @('digitalSignature', 'keyEncipherment')
        ekus                    = @('1.3.6.1.5.5.7.3.2')  # clientAuth
        validityInMonths        = $CertValidityMonths
    }
} | ConvertTo-Json -Depth 8
if ($Execute) {
    $tmpPol = New-TemporaryFile
    try {
        Set-Content -Path $tmpPol -Value $certPolicy -Encoding ascii
        az keyvault certificate create --vault-name $VaultName --name $mtlsCertName --policy "@$tmpPol" --only-show-errors --query 'id' -o tsv | Out-Null
    } finally { Remove-Item $tmpPol -Force -EA SilentlyContinue }
}
Write-Audit -Action 'kv.cert.create' -Detail ("{0} SAN=[{1}, {2}] clientAuth validityMonths={3} (covers production + sandbox + h2h)" -f $mtlsCertName, $prodHost, $sandboxHost, $CertValidityMonths)

# --- 3. JWT capability (on-demand via auth service; no static long-lived token) ---
Set-KvSecret -Name 'STANDARD-BANK-JWT-AUDIENCES' -Value ("$prodHost,$sandboxHost") -What 'tri-rail jwt audience allowlist'
Write-Audit -Action 'jwt.register' -Detail 'client-credentials grant issues short-lived RS256 JWT (aud covers all rails); no static token stored'

# --- 4. Users: Standard Bank service identity + Phemelo Ntsimane ---
$svcUserId = New-M365User -Upn $ServiceUserPrincipalName -DisplayName 'Standard Bank (KoreNet Tenant)' -Password $InitialM365Password
$phemeloId = New-M365User -Upn $PhemeloUserPrincipalName -DisplayName 'Phemelo Ntsimane' -Password $InitialM365Password
Set-KvSecret -Name 'STANDARD-BANK-KORENET-USER-UPN' -Value ([string]$ServiceUserPrincipalName) -What 'KoreNet<->M365 linked service identity'

# Standard Bank-side permissions: both users into the SB operators group.
Add-GroupMember -GroupId $SbSecurityGroupId -UserId $svcUserId -What 'SB permissions (service user)'
Add-GroupMember -GroupId $SbSecurityGroupId -UserId $phemeloId -What 'SB permissions (Phemelo)'

# Microsoft 365 Copilot license for Phemelo.
if ($Execute -and $phemeloId) {
    $skuId = az rest --method GET --uri 'https://graph.microsoft.com/v1.0/subscribedSkus' --only-show-errors --query "value[?skuPartNumber=='$CopilotSkuPartNumber'].skuId | [0]" -o tsv 2>$null
    if (-not [string]::IsNullOrWhiteSpace($skuId)) {
        $tmp = New-TemporaryFile
        try {
            $body = @{ addLicenses = @(@{ skuId = $skuId; disabledPlans = @() }); removeLicenses = @() } | ConvertTo-Json -Depth 6
            Set-Content -Path $tmp -Value $body -Encoding utf8
            az rest --method POST --uri "https://graph.microsoft.com/v1.0/users/$phemeloId/assignLicense" --headers 'Content-Type=application/json' --body "@$tmp" --only-show-errors 2>$null | Out-Null
        } finally { Remove-Item $tmp -Force -EA SilentlyContinue }
    } else {
        Write-Audit -Action 'license.warn' -Detail "Copilot SKU '$CopilotSkuPartNumber' not found in tenant - assign manually"
    }
}
Write-Audit -Action 'license.copilot' -Detail ("Microsoft 365 Copilot -> {0}" -f $PhemeloUserPrincipalName)

# Add Phemelo to the KoreNet Docs team.
$resolvedDocsTeam = $DocsTeamId
if ([string]::IsNullOrWhiteSpace($resolvedDocsTeam) -and $Execute) {
    $resolvedDocsTeam = az rest --method GET --uri "https://graph.microsoft.com/v1.0/groups?`$filter=displayName eq 'KoreNet Docs'" --only-show-errors --query 'value[0].id' -o tsv 2>$null
}
Add-GroupMember -GroupId $resolvedDocsTeam -UserId $phemeloId -What 'KoreNet Docs team membership (Phemelo)'

# --- 5. Welcome-pack ZIPs (initial password embedded for out-of-band delivery; not committed) ---
$gen = Join-Path $PSScriptRoot 'New-StandardBankWelcomePack.ps1'
if (-not (Test-Path $gen)) {
    Write-Audit -Action 'welcomepack.skip' -Detail "generator not found next to this script ($gen)"
} elseif ([string]::IsNullOrWhiteSpace($InitialM365Password)) {
    Write-Audit -Action 'welcomepack.skip' -Detail 'no InitialM365Password supplied (dry-run) - welcome packs not built'
} else {
    & $gen -OutputDir $OutputDir -InitialPassword $InitialM365Password `
        -Users @(
            @{ name = 'Standard Bank Service Identity'; upn = $ServiceUserPrincipalName; role = 'Integration / service' },
            @{ name = 'Phemelo Ntsimane';               upn = $PhemeloUserPrincipalName; role = 'Standard Bank operator (Copilot, Docs team)' }
        )
    Write-Audit -Action 'welcomepack.build' -Detail "welcome packs written under $OutputDir"
}

Write-Audit -Action 'complete' -Detail ('DONE (execute={0}). SANDBOX armed. PRODUCTION + H2H NOT armed (governed runbook only). Verify: GET https://{1}/api/v1/standardbank/h2h/credentials/status' -f [bool]$Execute, $prodHost)
if (-not $Execute) { Write-Host "`n(DRY-RUN) Re-run with -Execute to apply. No changes were made." -ForegroundColor Yellow }
