<#
.SYNOPSIS
    Stops cert-manager from overwriting wildcardcloudcert with per-host LE certs.

.DESCRIPTION
    Ingresses that reference wildcardcloudcert must NOT carry cert-manager.io/cluster-issuer
    annotations — cert-manager will issue a single-host cert into the shared secret name,
    breaking TLS for every other host in that namespace.

    This script removes cert-manager annotations from all ingresses whose TLS secretName
    is wildcardcloudcert or wildcardvipcert.

.PARAMETER DryRun
    Preview without applying.
#>
param([switch]$DryRun)

$ErrorActionPreference = "Stop"
$annotations = @(
    "cert-manager.io/cluster-issuer",
    "cert-manager.io/issuer",
    "cert-manager.io/acme-challenge-type"
)

$items = kubectl get ingress -A -o json | ConvertFrom-Json | Select-Object -ExpandProperty items
$patched = 0

foreach ($ing in $items) {
    $ns = $ing.metadata.namespace
    $name = $ing.metadata.name
<<<<<<< HEAD
    $usesWildcard = @($ing.spec.tls | Where-Object { $_.secretName -in @('wildcardcloudcert','wildcardvipcert') }).Count -gt 0
=======
    $usesWildcard = @($ing.spec.tls | Where-Object { $_.secretName -in @('wildcardcloudcert-fullchain','wildcardcloudcert','wildcard-korenet-cloud-tls','wildcardvipcert','korenetcloud') }).Count -gt 0
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    if (-not $usesWildcard) { continue }

    $toRemove = @($annotations | Where-Object { $ing.metadata.annotations.PSObject.Properties.Name -contains $_ })
    if ($toRemove.Count -eq 0) { continue }

    if ($DryRun) {
        Write-Host "[DRY-RUN] $ns/$name remove: $($toRemove -join ', ')" -ForegroundColor Yellow
        $patched++
        continue
    }

    foreach ($ann in $toRemove) {
        kubectl annotate ingress $name -n $ns "$ann-" 2>$null | Out-Null
    }
    Write-Host "Stripped cert-manager annotations from $ns/$name" -ForegroundColor Green
    $patched++
}

Write-Host "`nDone — updated $patched ingresses." -ForegroundColor Cyan
