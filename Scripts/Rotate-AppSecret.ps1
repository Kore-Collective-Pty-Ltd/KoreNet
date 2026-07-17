#Requires -Version 7.0
<#
.SYNOPSIS
  Rotate an Azure AD app-registration client secret and store the VALUE in Key Vault.
  The secret value is NEVER written to stdout (only success/failure + a token self-test).

.PARAMETER AppId       Application (client) id of the app registration to rotate.
.PARAMETER SecretName  Key Vault secret name to store the new value under.
.PARAMETER Vault       Key Vault name (default koreconfigsa).
.PARAMETER Years       Validity of the new credential (default 1).
.PARAMETER TenantId    Tenant for the token self-test (default from teams-tenant-id secret).

.NOTES
  Uses `az ad app credential reset --append` so existing valid credentials are preserved.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$AppId,
    [Parameter(Mandatory)][string]$SecretName,
    [string]$Vault = 'koreconfigsa',
    [int]$Years = 1,
    [string]$TenantId
)
$ErrorActionPreference = 'Stop'
$correlationId = [guid]::NewGuid().ToString()
function L($sev,$msg,$ctx){ $e=[ordered]@{timestamp=(Get-Date).ToUniversalTime().ToString('o');severity=$sev;source='Rotate-AppSecret';correlationId=$correlationId;message=$msg}; if($ctx){$e.context=$ctx}; Write-Host ($e|ConvertTo-Json -Compress -Depth 6) }

if (-not $TenantId) { $TenantId = (az keyvault secret show --vault-name $Vault --name 'teams-tenant-id' --query value -o tsv).Trim() }

L INFO "Rotating app credential (append)" @{ appId=$AppId; secretName=$SecretName; vault=$Vault; years=$Years }

# Reset with --append: adds a NEW password without deleting existing credentials.
# NOTE: az writes a credential-protection WARNING to stderr; keep streams separate so it
# does not contaminate the captured secret value on stdout.
$displayName = "kv-$SecretName-$(Get-Date -Format yyyyMMdd)"
$outFile = Join-Path $env:TEMP "rot_$([guid]::NewGuid().ToString('N').Substring(0,8)).txt"
$errFile = "$outFile.err"
az ad app credential reset --id $AppId --append --display-name $displayName --years $Years --query password -o tsv 1>$outFile 2>$errFile
$exit = $LASTEXITCODE
$newSecret = (Get-Content $outFile -Raw -ErrorAction SilentlyContinue)
Remove-Item $outFile,$errFile -Force -ErrorAction SilentlyContinue
if ($exit -ne 0 -or [string]::IsNullOrWhiteSpace($newSecret)) {
    L CRITICAL "Credential reset failed" @{ appId=$AppId; exit=$exit }
    throw "az ad app credential reset failed for $AppId"
}
$newSecret = $newSecret.Trim()
L INFO "New credential generated (value withheld)" @{ appId=$AppId; length=$newSecret.Length; displayName=$displayName }

# Store the VALUE in Key Vault (output suppressed so the value is never echoed).
az keyvault secret set --vault-name $Vault --name $SecretName --value $newSecret --output none
if ($LASTEXITCODE -ne 0) { L CRITICAL "Key Vault set failed" @{ vault=$Vault; secretName=$SecretName }; throw "keyvault secret set failed" }
L INFO "Stored new secret value in Key Vault" @{ vault=$Vault; secretName=$SecretName }

# Self-test: acquire an app-only token with the new secret. May take a few seconds to propagate.
$ok = $false; $attempt = 0
while (-not $ok -and $attempt -lt 6) {
    $attempt++
    try {
        $resp = Invoke-RestMethod -Method POST -Uri "https://login.microsoftonline.com/$TenantId/oauth2/v2.0/token" -Body @{
            client_id=$AppId; client_secret=$newSecret; scope='https://graph.microsoft.com/.default'; grant_type='client_credentials'
        }
        if ($resp.access_token) { $ok = $true }
    } catch {
        Start-Sleep -Seconds 5
    }
}
$newSecret = $null; [System.GC]::Collect()
if ($ok) { L INFO "Token self-test PASSED" @{ appId=$AppId; attempts=$attempt } }
else     { L HIGH "Token self-test not yet passing (AAD propagation delay possible)" @{ appId=$AppId; attempts=$attempt } }
Write-Host "ROTATION_RESULT: appId=$AppId secretName=$SecretName tokenSelfTest=$ok"
