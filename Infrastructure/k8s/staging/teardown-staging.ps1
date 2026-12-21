<#
.SYNOPSIS
    Tears down the KoreNet staging environment.

.DESCRIPTION
    Deletes the entire `korenet-staging` namespace (and everything in it,
    including the generated Secret). Production namespaces are never touched.
    Gated behind an explicit confirmation because it is destructive.

.PARAMETER Yes
    Skip the interactive confirmation.

.EXAMPLE
    ./teardown-staging.ps1
    ./teardown-staging.ps1 -Yes
#>
[CmdletBinding()]
param([switch]$Yes)

$ErrorActionPreference = 'Stop'
$ns = 'korenet-staging'
$ctx = (kubectl config current-context) 2>$null

Write-Host "=== KoreNet staging teardown ==="
Write-Host "  kube context : $ctx"
Write-Host "  namespace    : $ns (will be DELETED)"

if (-not $Yes) {
    $reply = Read-Host "Delete namespace '$ns' on context '$ctx'? (yes/no)"
    if ($reply -ne 'yes') { Write-Host 'Aborted.'; exit 1 }
}

kubectl delete namespace $ns --ignore-not-found=true
Write-Host ">> Staging namespace '$ns' deleted."
