<#
.SYNOPSIS
    Generates the `korenet-staging-secrets` Kubernetes Secret for the KoreNet
    staging environment using freshly-generated random values.

.DESCRIPTION
    Doctrine: no hardcoded secrets in git. This script creates (or rotates) the
    staging Secret at apply time from cryptographically-random values. The
    values only ever live in the cluster Secret — never in the repo.

    Idempotent: re-running rotates the admin password / JWT secret / signing key
    unless -KeepExisting is passed (in which case it no-ops if the Secret already
    exists).

.PARAMETER Namespace
    Target namespace. Defaults to korenet-staging.

.PARAMETER KeepExisting
    If the Secret already exists, leave it untouched instead of rotating.

.EXAMPLE
    ./secret.generate.ps1
    ./secret.generate.ps1 -KeepExisting
#>
[CmdletBinding()]
param(
    [string]$Namespace = 'korenet-staging',
    [switch]$KeepExisting
)

$ErrorActionPreference = 'Stop'

function New-RandomSecret {
    param([int]$Bytes = 32, [switch]$Hex)
    $buffer = New-Object 'System.Byte[]' $Bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($buffer)
    if ($Hex) { return -join ($buffer | ForEach-Object { $_.ToString('x2') }) }
    # URL-safe base64 (no +/=)
    return [Convert]::ToBase64String($buffer).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

# Ensure the namespace exists before creating the Secret.
kubectl get namespace $Namespace *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host ">> Namespace '$Namespace' not found; apply namespace.yaml first (apply-staging.ps1 does this)."
    exit 1
}

$exists = $false
kubectl get secret korenet-staging-secrets -n $Namespace *> $null
if ($LASTEXITCODE -eq 0) { $exists = $true }

if ($exists -and $KeepExisting) {
    Write-Host ">> korenet-staging-secrets already exists and -KeepExisting set; leaving untouched."
    exit 0
}

$adminPassword = New-RandomSecret -Bytes 18            # ~24-char URL-safe password
$jwtSecret     = New-RandomSecret -Bytes 48            # >=32 bytes for HS256
$signingKey    = New-RandomSecret -Bytes 32 -Hex       # 64-char hex signing key

# Create/replace the Secret via a dry-run manifest piped to apply (never echoes
# the values to the console; kubectl reads them from stdin).
$manifest = @"
apiVersion: v1
kind: Secret
metadata:
  name: korenet-staging-secrets
  namespace: $Namespace
  labels:
    app: korenet-staging-fastapi
    korenet.cloud/environment: staging
type: Opaque
stringData:
  KORENET_ADMIN_PASSWORD: "$adminPassword"
  KORENET_JWT_SECRET: "$jwtSecret"
  KORENET_SIGNING_KEY: "$signingKey"
"@

$manifest | kubectl apply -f - | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Failed to apply korenet-staging-secrets" }

$verb = if ($exists) { 'rotated' } else { 'created' }
Write-Host ">> korenet-staging-secrets $verb in namespace '$Namespace' (values NOT printed)."
