<#
.SYNOPSIS
    Patches ALL nginx Ingress resources across the korenet AKS cluster with the
    sovereign zero-trust annotation set.

.DESCRIPTION
    Applies three annotation blocks depending on the ingress type:
      1. mTLS variant  ? ingresses whose name matches $MtlsNames (korenet-api, wildcard).
      2. Teams-embed   ? ingresses whose name matches $TeamsEmbedNames (teams-static-tabs).
      3. auth-url      ? all other ingresses (routes to non-korenet-api backend services).

    Idempotent: --overwrite is passed to kubectl annotate so re-runs are safe.
    Requires kubectl authenticated to akskoreneet.

.PARAMETER DryRun
    Print what would be annotated without applying.

.PARAMETER Namespace
    Limit to a specific namespace. Defaults to all namespaces (--all-namespaces).

.EXAMPLE
    .\Patch-AllIngressesZeroTrust.ps1 -DryRun
    .\Patch-AllIngressesZeroTrust.ps1
    .\Patch-AllIngressesZeroTrust.ps1 -Namespace korenet
#>
param(
    [switch]$DryRun,
    [string]$Namespace = ""
)

$ErrorActionPreference = "Stop"

# ?? annotation sets ??????????????????????????????????????????????????????????

$CommonAnnotations = @{
    "nginx.ingress.kubernetes.io/enable-modsecurity"    = "true"
    "nginx.ingress.kubernetes.io/limit-rps"              = "50"
    "nginx.ingress.kubernetes.io/limit-connections"      = "20"
    "nginx.ingress.kubernetes.io/ssl-redirect"           = "true"
    "nginx.ingress.kubernetes.io/force-ssl-redirect"     = "true"
    "korenet.cloud/zero-trust"                           = "enabled"
}

$AuthUrlAnnotations = @{
    "nginx.ingress.kubernetes.io/auth-url"              = "http://korenet-korenet-api.default.svc.cluster.local:8080/api/v1/fleet/zero-trust/validate"
    "nginx.ingress.kubernetes.io/auth-response-headers" = "X-Correlation-Id,X-Zero-Trust-RequestId,X-LICK-Validated"
    "nginx.ingress.kubernetes.io/auth-snippet"          = "proxy_set_header X-Zero-Trust-Probe `"sovereign-gate`";`nproxy_set_header X-Original-URI `$request_uri;"
} + $CommonAnnotations

$MtlsAnnotations = @{
    "nginx.ingress.kubernetes.io/auth-tls-secret"                  = "korenet/korenet-client-mtls"
    "nginx.ingress.kubernetes.io/auth-tls-verify-client"           = "optional"
    "nginx.ingress.kubernetes.io/auth-tls-verify-depth"            = "2"
    "nginx.ingress.kubernetes.io/auth-tls-pass-certificate-to-upstream" = "true"
    "nginx.ingress.kubernetes.io/limit-rps"                        = "100"
    "nginx.ingress.kubernetes.io/limit-connections"                = "50"
    "nginx.ingress.kubernetes.io/enable-modsecurity"               = "true"
    "nginx.ingress.kubernetes.io/ssl-redirect"                     = "true"
    "nginx.ingress.kubernetes.io/force-ssl-redirect"               = "true"
    "korenet.cloud/zero-trust"                                     = "enabled"
}

$TeamsEmbedAnnotations = @{
    "nginx.ingress.kubernetes.io/limit-rps"          = "20"
    "nginx.ingress.kubernetes.io/limit-connections"  = "10"
    "nginx.ingress.kubernetes.io/ssl-redirect"       = "true"
    "nginx.ingress.kubernetes.io/force-ssl-redirect" = "true"
    "korenet.cloud/zero-trust"                       = "enabled"
}

# Ingress names that should use mTLS (route to korenet-api; ZeroTrustMiddleware in-process)
$MtlsNames    = @(
    "korenet-api",
    "korenet-api-fixed",
    "korenet-cloud-wildcard",
    "bank-api",
    "korenet-api-sovereign-routes"
)

# Ingress names for Teams embed static tabs (allowlist; no auth-url, no mTLS)
$TeamsEmbedNames = @("teams-static-tabs-api-host", "teams-static-tabs")

# M365 portal ingresses must allow public /auth/* before zero-trust auth-url gate
$PortalM365Names = @(
    "korenet-admin-portal",
    "admin-portal",
    "admin",
    "settlements-dashboard",
    "treasury-dashboard",
    "korenet-payments",
    "bank-dashboard",
    "korenet-banking",
    "banking",
    "crm-portal",
    "ledger-dashboard",
    "exchange-dashboard",
    "vault-dashboard",
    "korevault-master",
    "korevault",
    "koresafe",
    "swift-dashboard",
    "kma"
)

$PortalM365Annotations = @{
    "nginx.ingress.kubernetes.io/limit-rps"          = "50"
    "nginx.ingress.kubernetes.io/limit-connections"  = "20"
    "nginx.ingress.kubernetes.io/ssl-redirect"       = "true"
    "nginx.ingress.kubernetes.io/force-ssl-redirect" = "true"
    "korenet.cloud/zero-trust"                       = "portal-m365"
} + @{
    "nginx.ingress.kubernetes.io/auth-url"              = $null
    "nginx.ingress.kubernetes.io/auth-response-headers" = $null
    "nginx.ingress.kubernetes.io/auth-snippet"          = $null
    "nginx.ingress.kubernetes.io/rewrite-target"        = $null
}

# ?? helpers ???????????????????????????????????????????????????????????????????

function Invoke-KubectlChecked {
    param([Parameter(Mandatory)][string[]]$ArgumentList)
    & kubectl @ArgumentList
    if ($LASTEXITCODE -ne 0) {
        throw "kubectl failed: $(($ArgumentList -join ' ')) (exit $LASTEXITCODE)"
    }
}

function Get-AnnotationArgs([hashtable]$annotations) {
    $annotations.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }
}

# ?? discover ingresses ????????????????????????????????????????????????????????

Write-Host "`n=== Sovereign Zero-Trust Ingress Patcher ===" -ForegroundColor Cyan
Write-Host "DryRun: $DryRun" -ForegroundColor Gray

$nsArgs = if ($Namespace) { @('-n', $Namespace) } else { @('--all-namespaces') }
if ($Namespace) {
    $raw = kubectl get ingress -n $Namespace -o json 2>&1
} else {
    $raw = kubectl get ingress --all-namespaces -o json 2>&1
}
if ($LASTEXITCODE -ne 0) { throw "Failed to list ingresses: $raw" }

$ingresses = ($raw | ConvertFrom-Json).items

Write-Host "Found $($ingresses.Count) ingress resources." -ForegroundColor Gray

$patched = 0; $skipped = 0; $failed = 0

foreach ($ing in $ingresses) {
    $name = $ing.metadata.name
    $ns   = $ing.metadata.namespace

    # Skip ingress classes that cannot use nginx auth-url annotations.
    $class = $ing.metadata.annotations.'kubernetes.io/ingress.class'
    $specClass = $ing.spec.ingressClassName
    $supportedClasses = @('nginx', 'webapprouting.kubernetes.azure.com')
    if ($class -and ($supportedClasses -notcontains $class)) { $skipped++; continue }
    if ($specClass -and ($supportedClasses -notcontains $specClass)) { $skipped++; continue }

    # Select annotation set
    if ($MtlsNames -contains $name) {
        $annotSet  = $MtlsAnnotations
        $variant   = "mTLS"
    } elseif ($TeamsEmbedNames -contains $name) {
        $annotSet  = $TeamsEmbedAnnotations
        $variant   = "teams-embed"
    } elseif ($PortalM365Names -contains $name) {
        $annotSet  = $PortalM365Annotations
        $variant   = "portal-m365"
    } else {
        $annotSet  = $AuthUrlAnnotations
        $variant   = "auth-url"
    }

    $annotArgs = @()
    foreach ($entry in $annotSet.GetEnumerator()) {
        if ($null -eq $entry.Value) {
            $annotArgs += "$($entry.Key)-"
        } else {
            $annotArgs += "$($entry.Key)=$($entry.Value)"
        }
    }

    Write-Host "  [$variant] $ns/$name" -ForegroundColor $(switch ($variant) {
        "mTLS"        { "Cyan"   }
        "teams-embed" { "Yellow" }
        "portal-m365" { "Green"  }
        default       { "White"  }
    })

    if ($DryRun) {
        $skipped++
        continue
    }

    try {
        Invoke-KubectlChecked -ArgumentList (@(
            'annotate', 'ingress', $name,
            '-n', $ns,
            '--overwrite'
        ) + $annotArgs)
        $patched++
    } catch {
        Write-Warning "  FAILED $ns/$name ? $_"
        $failed++
    }
}

Write-Host "`n=== Summary ===" -ForegroundColor White
Write-Host "Patched : $patched"
Write-Host "Skipped : $skipped  (non-nginx or dry-run)"
Write-Host "Failed  : $failed"

if ($failed -gt 0) { exit 1 }
Write-Host "`nAll ingresses are now zero-trust enforced." -ForegroundColor Green
