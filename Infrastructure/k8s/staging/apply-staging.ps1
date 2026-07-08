<#
.SYNOPSIS
    Applies the KoreNet staging environment to the current kube context.

.DESCRIPTION
    Order of operations:
      1. Show the current kube context + confirm (staging still touches a shared
         cluster, so this is gated).
      2. Apply the namespace.
      3. Generate the staging Secret from random values (secret.generate.ps1).
      4. `kubectl apply -k` the staging kustomization (deployment/service/ingress).
      5. Wait for the rollout and print the resulting resources.

    Nothing here touches production namespaces (default / korenet). Everything
    lands in `korenet-staging`.

.PARAMETER ImageTag
    Optional image tag to deploy (patched into kustomization at apply time).
    Defaults to the tag already in kustomization.yaml (`staging`).

.PARAMETER Yes
    Skip the interactive confirmation.

.EXAMPLE
    ./apply-staging.ps1
    ./apply-staging.ps1 -ImageTag 90.0.5 -Yes
#>
[CmdletBinding()]
param(
    [string]$ImageTag,
    [switch]$Yes
)

$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$ns = 'korenet-staging'

$ctx = (kubectl config current-context) 2>$null
Write-Host "=== KoreNet staging apply ==="
Write-Host "  kube context : $ctx"
Write-Host "  namespace    : $ns (isolated; production namespaces untouched)"
Write-Host "  image tag    : $(if ($ImageTag) { $ImageTag } else { 'staging (from kustomization.yaml)' })"

if (-not $Yes) {
    $reply = Read-Host "Apply staging to context '$ctx'? (yes/no)"
    if ($reply -ne 'yes') { Write-Host 'Aborted.'; exit 1 }
}

# 1. Namespace first (Secret + kustomize both need it).
kubectl apply -f (Join-Path $here 'namespace.yaml')
if ($LASTEXITCODE -ne 0) { throw 'namespace apply failed' }

# 2. Secret from random values (never committed).
& (Join-Path $here 'secret.generate.ps1') -Namespace $ns -KeepExisting
if ($LASTEXITCODE -ne 0) { throw 'secret generation failed' }

# 3. Optional image tag override.
if ($ImageTag) {
    Push-Location $here
    try {
        kubectl kustomize . > $null   # validate kustomization parses
        # Use `kubectl set image` after apply rather than mutating the file in git.
    } finally { Pop-Location }
}

# 4. Apply the kustomization.
kubectl apply -k $here
if ($LASTEXITCODE -ne 0) { throw 'kustomize apply failed' }

# 5. Optional tag override applied to the live deployment (keeps git file clean).
if ($ImageTag) {
    kubectl set image deployment/korenet-staging-fastapi `
        korenet-staging-fastapi="korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:$ImageTag" -n $ns
}

Write-Host '>> Waiting for rollout...'
kubectl rollout status deployment/korenet-staging-fastapi -n $ns --timeout=180s

Write-Host '=== staging resources ==='
kubectl get deploy,svc,ingress,pods -n $ns
Write-Host ''
Write-Host '>> Staging URL (once DNS + cert are ready): https://staging-api.korenet.cloud/api/v1/health'
