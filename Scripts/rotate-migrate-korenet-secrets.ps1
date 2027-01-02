<#
.SYNOPSIS
  Rotate + migrate the KoreNet `korenet-secrets` store to Key Vault / CSI.

.DESCRIPTION
  Remediates the exposure where `korenet-secrets` (namespace default) is a PLAIN
  Kubernetes Secret whose values are returned in cleartext by `kubectl get -o json`
  and were inlined in a last-applied-configuration annotation.

  This script is STAGED and SAFE-BY-DEFAULT:
    - Phase `plan`    : inventory only. Prints KEY NAMES + KV presence. Never values.
    - Phase `migrate` : non-destructive. Ensures every key exists in Key Vault
                        (copies the CURRENT value to KV only if absent), then emits
                        a SecretProviderClass so the k8s Secret becomes KV-backed
                        via the Secrets Store CSI driver. No values are rotated.
    - Phase `rotate`  : opt-in, per-category, one category at a time. Generates NEW
                        values, writes them straight to Key Vault, and prints the
                        services that must be rolled out afterward. LICK / signing /
                        HMAC rotation additionally requires -IAcceptSignatureInvalidation
                        because it invalidates existing sovereign signatures.

  SECURITY: secret values are only ever held in local variables and piped into
  `az keyvault secret set`. Nothing is written to stdout, logs, or files.
  Run this ONLY on a trusted operator workstation, NEVER via an agent whose
  terminal output is captured.

.NOTES
  Prereqs: az CLI (logged in), kubectl (correct context), Key Vault set/list perms,
  and (for rotate) AAD app credential permissions for the bot apps.
#>
[CmdletBinding()]
param(
  [ValidateSet('plan','migrate','rotate')]
  [string]$Phase = 'plan',

  [string]$Namespace = 'default',
  [string]$SecretName = 'korenet-secrets',
  [string]$KeyVault = 'koreconfigsa',

  # rotate phase: which category to rotate (one at a time, deliberately)
  [ValidateSet('database','redis','servicebus','jwt','bots','external-bank','blockchain','lick-signing')]
  [string]$RotateCategory,

  # required to rotate LICK / signing / HMAC keys (invalidates existing signatures)
  [switch]$IAcceptSignatureInvalidation
)

$ErrorActionPreference = 'Stop'

# Managed Azure SQL identity/credential changes require a separately governed
# rotation plan; never generate or publish a database password from this tool.
if ($Phase -eq 'rotate' -and $RotateCategory -eq 'database') {
  throw "FAIL-CLOSED: database rotation requires the approved Azure SQL identity or credential rotation runbook. No Key Vault values changed."
}

function Get-SecretKeyNames {
  # Returns key names only. Never returns or prints values.
  (kubectl -n $Namespace get secret $SecretName -o jsonpath='{range .data.*}{"\n"}{end}') | Out-Null
  $json = kubectl -n $Namespace get secret $SecretName -o json | ConvertFrom-Json
  return @($json.data.PSObject.Properties.Name)
}

function Get-SecretValueRaw([string]$key) {
  # Reads a single value into a variable (base64-decoded). Caller must NOT print it.
  $b64 = kubectl -n $Namespace get secret $SecretName -o jsonpath="{.data.$key}"
  if ([string]::IsNullOrEmpty($b64)) { return $null }
  return [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($b64))
}

function KvSecretExists([string]$name) {
  az keyvault secret show --vault-name $KeyVault --name $name --query id -o tsv 2>$null | Out-Null
  return ($LASTEXITCODE -eq 0)
}

function ToKvName([string]$k) {
  # Key Vault names allow alphanumerics and dashes only.
  return ($k -replace '[^a-zA-Z0-9-]', '-')
}

# ---------------------------------------------------------------------------
switch ($Phase) {

  'plan' {
    Write-Host "== PLAN: $Namespace/$SecretName vs Key Vault $KeyVault =="
    $keys = Get-SecretKeyNames
    Write-Host ("Total keys in {0}: {1}" -f $SecretName, $keys.Count)
    $missing = @(); $present = 0; $placeholders = @()
    foreach ($k in $keys) {
      $kvName = ToKvName $k
      if (KvSecretExists $kvName) { $present++ } else { $missing += $k }
      # Detect placeholder values WITHOUT printing them.
      $v = Get-SecretValueRaw $k
      if ($v -and ($v -like 'placeholder*' -or $v -eq 'PLACEHOLDER' -or $v -like '*NEEDS-REAL-VALUE*')) { $placeholders += $k }
      Remove-Variable v -ErrorAction SilentlyContinue
    }
    Write-Host ("Keys already in Key Vault : {0}" -f $present)
    Write-Host ("Keys MISSING from Key Vault: {0}" -f $missing.Count)
    if ($missing.Count) { $missing | ForEach-Object { "  - $_" } }
    Write-Host ("Keys that look like PLACEHOLDERS (need real values): {0}" -f $placeholders.Count)
    if ($placeholders.Count) { $placeholders | ForEach-Object { "  ! $_" } }
    Write-Host "`nNext: run with -Phase migrate to make the store Key Vault-backed (non-destructive)."
  }

  'migrate' {
    Write-Host "== MIGRATE (non-destructive): ensure KV has all values, then emit SecretProviderClass =="
    $keys = Get-SecretKeyNames
    $copied = 0
    foreach ($k in $keys) {
      $kvName = ToKvName $k
      if (KvSecretExists $kvName) { continue }
      $val = Get-SecretValueRaw $k
      if ([string]::IsNullOrEmpty($val)) { Write-Host "  skip (empty): $k"; continue }
      az keyvault secret set --vault-name $KeyVault --name $kvName --value $val --output none
      if ($LASTEXITCODE -eq 0) { $copied++; Write-Host "  copied -> KV: $kvName" } else { Write-Host "  FAILED KV set: $kvName" }
      Remove-Variable val -ErrorAction SilentlyContinue
    }
    Write-Host ("Copied {0} missing key(s) to Key Vault." -f $copied)

    # Emit a SecretProviderClass mapping KV -> the same k8s Secret name, so the
    # store becomes CSI-synced. Review and apply deliberately; then mount it on
    # the consuming deployments and remove the plain Secret.
    $spcPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'deploy/k8s/secrets/korenet-secrets-spc.yaml'
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $spcPath) | Out-Null
    $objects = ($keys | ForEach-Object { "        - |`n          objectName: `"$(ToKvName $_)`"`n          objectType: secret" }) -join "`n"
    $data = ($keys | ForEach-Object { "    - objectName: `"$(ToKvName $_)`"`n      key: `"$_`"" }) -join "`n"
    @"
# GENERATED by rotate-migrate-korenet-secrets.ps1 (Phase migrate).
# Review before applying. Makes korenet-secrets Key Vault-backed via CSI.
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: korenet-secrets-spc
  namespace: $Namespace
spec:
  provider: azure
  parameters:
    usePodIdentity: "false"
    useVMManagedIdentity: "false"
    clientID: "<WORKLOAD_IDENTITY_CLIENT_ID>"   # fill with the msi/workload-identity clientId
    keyvaultName: "$KeyVault"
    tenantId: "<TENANT_ID>"
    objects: |
      array:
$objects
  secretObjects:
  - secretName: $SecretName
    type: Opaque
    data:
$data
"@ | Set-Content -Path $spcPath -Encoding utf8
    Write-Host "Wrote SecretProviderClass: $spcPath"
    Write-Host "Review it, fill clientID/tenantId, apply, mount on consumers, then delete the plain Secret."
  }

  'rotate' {
    if (-not $RotateCategory) { throw "Specify -RotateCategory (one at a time)." }
    Write-Host "== ROTATE category: $RotateCategory (writes NEW values to Key Vault only) =="

    $categoryKeys = @{
      'redis'         = @('REDIS_PASSWORD','redis-password')
      'servicebus'    = @()   # rotate the SAS key in Azure, then update KV connection strings
      'jwt'           = @('JWT_SECRET_KEY','jwt-secret','jwt-secret-key','JWT__SecretKey')
      'bots'          = @()   # handled below via AAD credential reset
      'external-bank' = @('CITIBANK_API_KEY','CITIBANK_OPERATOR_APPROVAL_SECRET','KRAKEN_API_KEY','KRAKEN_API_SECRET','PAYSHAP_API_SECRET')
      'blockchain'    = @('ETHEREUM_PRIVATE_KEY','BITCOIN_RPC_PASSWORD')
      'lick-signing'  = @('KORE-LICK-HMAC-KEY','lick-hmac-key','lick-secret-key','KORENET_SIGNING_KEY','korevault-hmac-key')
    }

    if ($RotateCategory -eq 'lick-signing' -and -not $IAcceptSignatureInvalidation) {
      throw "Refusing: rotating LICK/signing keys invalidates existing sovereign signatures. Re-run with -IAcceptSignatureInvalidation in a coordinated change window."
    }
    if ($RotateCategory -in @('external-bank','blockchain')) {
      Write-Host "NOTE: $RotateCategory secrets are rotated at the PROVIDER (bank/chain), not generated here."
      Write-Host "This will only push a value you paste; provider-side rotation is a manual step."
    }

    switch ($RotateCategory) {
      'bots' {
        # Reset each bot AAD app credential and store to KV. Never prints the value.
        $bots = kubectl -n $Namespace get secret $SecretName -o json | ConvertFrom-Json |
          ForEach-Object { $_.data.PSObject.Properties.Name } | Where-Object { $_ -like 'bot-secret-*' }
        Write-Host "Found $($bots.Count) bot-secret-* keys. Provide the AAD appId per bot to rotate; skipping auto-map for safety."
        Write-Host "Use: az ad app credential reset --id <appId> --append --years 2 --query password -o tsv  (never echo) | az keyvault secret set ..."
      }
      default {
        foreach ($k in $categoryKeys[$RotateCategory]) {
          $kvName = ToKvName $k
          # Generate a strong random value for machine secrets (not for provider keys).
          if ($RotateCategory -in @('external-bank','blockchain')) {
            Write-Host "  $k : paste provider-rotated value into KV manually: az keyvault secret set --vault-name $KeyVault --name $kvName --value <NEW>"
            continue
          }
          $new = [Convert]::ToBase64String([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
          az keyvault secret set --vault-name $KeyVault --name $kvName --value $new --output none
          if ($LASTEXITCODE -eq 0) { Write-Host "  rotated -> KV: $kvName" } else { Write-Host "  FAILED: $kvName" }
          Remove-Variable new -ErrorAction SilentlyContinue
        }
      }
    }

    Write-Host "`nAFTER rotation you MUST:"
    Write-Host "  1. Sync KV -> korenet-secrets (CSI refresh or recreate the k8s Secret from KV)."
    Write-Host "  2. Roll out every consumer of the rotated key (staged, verify health each)."
    Write-Host "  3. Azure SQL identity or credential rotation is handled by its approved runbook."
    Write-Host "  4. For 'servicebus': regenerate the SAS key in Azure and update the connection strings in KV."
  }
}
