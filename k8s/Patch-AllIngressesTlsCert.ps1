<#
.SYNOPSIS
<<<<<<< HEAD
    Patches ALL nginx Ingress resources to use the canonical wildcardcloudcert TLS secret.

.DESCRIPTION
    Ensures every *.korenet.cloud ingress references the Azure Key Vault wildcard
    certificate secret (wildcardcloudcert) synced by tlsSync / SecretProviderClass.

    Idempotent: skips ingresses already on wildcardcloudcert or wildcardvipcert.
=======
    Patches ALL nginx Ingress resources to use the canonical wildcardcloudcert-fullchain TLS secret.

.DESCRIPTION
    Ensures every *.korenet.cloud ingress references the GoDaddy full-chain TLS secret
    (wildcardcloudcert-fullchain: leaf + Go Daddy Secure Certificate Authority - G2).

    Idempotent: skips ingresses already on wildcardcloudcert-fullchain or wildcardvipcert.
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    Requires kubectl authenticated to the target AKS cluster.

.PARAMETER DryRun
    Print what would be patched without applying.

.PARAMETER Namespace
    Limit to a specific namespace. Defaults to all namespaces.

.EXAMPLE
    .\Patch-AllIngressesTlsCert.ps1 -DryRun
    .\Patch-AllIngressesTlsCert.ps1
    .\Patch-AllIngressesTlsCert.ps1 -Namespace korenet
#>
param(
    [switch]$DryRun,
    [string]$Namespace = ""
)

$ErrorActionPreference = "Stop"

<<<<<<< HEAD
$TargetCloudSecret = "wildcardcloudcert"
$TargetVipSecret   = "wildcardvipcert"
$LegacySecrets = @(
    "wildcard-korenet-cloud-tls",
=======
$TargetCloudSecret = "wildcardcloudcert-fullchain"
$TargetVipSecret   = "wildcardvipcert"
$LegacySecrets = @(
    "wildcardcloudcert",
    "wildcard-korenet-cloud-tls",
    "crm-portal-tls",
    "ncd-portal-tls",
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    "korenet-wildcard-cloud-tls",
    "korenet-api-tls",
    "korenet-api-wildcard-tls",
    "korenet-v13-api-tls",
    "korenetcloud",
    "korenetcloud-tls",
    "korenet-cloud-wildcard",
    "korevault-tls",
    "treasury-tls",
    "koretreasury-tls",
    "cryptohost-korenet-tls",
    "wildcardcloudcert-nfw7x",
    "teams-korenet-cloud-tls",
    "teams-bot-korenet-cloud-tls",
    "koreops-korenet-cloud-tls",
    "korechain-besu-tls",
    "btc-rpc-korenet-cloud-tls",
    "database-service-tls"
)

function Get-IngressJson {
    if ($Namespace) {
        kubectl get ingress -n $Namespace -o json 2>$null | ConvertFrom-Json
    } else {
        kubectl get ingress -A -o json 2>$null | ConvertFrom-Json
    }
}

$items = Get-IngressJson
if (-not $items -or -not $items.items) {
    Write-Host "No ingress resources found." -ForegroundColor Yellow
    exit 0
}

$patched = 0
$skipped = 0
$errors  = 0

foreach ($ing in $items.items) {
    $ns   = $ing.metadata.namespace
    $name = $ing.metadata.name
    if (-not $ing.spec.tls) { $skipped++; continue }

    $locked = $ing.metadata.annotations.'korenet.io/tls-secret-locked'
    if ($locked) {
        Write-Host "SKIP $ns/$name (tls-secret-locked=$locked)" -ForegroundColor DarkGray
        $skipped++
        continue
    }

    $ops = [System.Collections.Generic.List[string]]::new()
    for ($i = 0; $i -lt $ing.spec.tls.Count; $i++) {
        $tlsEntry = $ing.spec.tls[$i]
        $current  = $tlsEntry.secretName
        if (-not $current) { continue }
        if ($current -in @($TargetCloudSecret, $TargetVipSecret)) { continue }

        $hosts = @($tlsEntry.hosts)
        $target = if ($hosts | Where-Object { $_ -like "*.korenet.vip" -or $_ -eq "korenet.vip" }) {
            $TargetVipSecret
        } else {
            $TargetCloudSecret
        }

        if ($current -notin $LegacySecrets -and $current -ne $target) {
            Write-Host "WARN $ns/$name tls[$i] uses non-legacy secret '$current' � leaving unchanged" -ForegroundColor Yellow
            continue
        }

        $ops.Add("{`"op`":`"replace`",`"path`":`"/spec/tls/$i/secretName`",`"value`":`"$target`"}")
    }

    if ($ops.Count -eq 0) { $skipped++; continue }

    $patchContent = '[' + ($ops -join ',') + ']'
    $patchFile = Join-Path $env:TEMP "kn-tls-$ns-$name.json"
    [System.IO.File]::WriteAllText($patchFile, $patchContent, [System.Text.Encoding]::UTF8)

    if ($DryRun) {
        Write-Host "[DRY-RUN] would patch $ns/$name -> $TargetCloudSecret" -ForegroundColor Cyan
        Remove-Item $patchFile -Force
        $patched++
        continue
    }

    $result = kubectl patch ingress $name -n $ns --type=json --patch-file=$patchFile 2>&1
    Remove-Item $patchFile -Force
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Patched $ns/$name" -ForegroundColor Green
        $patched++
    } else {
        Write-Host "FAIL $ns/$name : $result" -ForegroundColor Red
        $errors++
    }
}

Write-Host "`nDone � patched: $patched | skipped: $skipped | errors: $errors" -ForegroundColor Cyan
