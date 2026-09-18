<#
.SYNOPSIS
    Propagates the fleet wildcard TLS certificate to wildcardcloudcert in every namespace.

.DESCRIPTION
    cert-manager was overwriting wildcardcloudcert with per-host Let's Encrypt certs,
    breaking TLS for most ingresses. The authoritative wildcard lives in
    korenet-api-wildcard-tls (CN=*.korenet.cloud, synced from Azure Key Vault).

    This script:
      1. Copies korenet-api-wildcard-tls -> wildcardcloudcert in all ingress namespaces
      2. Deletes rogue cert-manager Certificate CRs that re-issue single-host certs
         into wildcardcloudcert (preserves true wildcard CRs)

.PARAMETER DryRun
    Preview actions without applying.

.PARAMETER SourceNamespace
    Namespace containing the source korenet-api-wildcard-tls secret.

.EXAMPLE
    .\Sync-WildcardTlsToFleet.ps1 -DryRun
    .\Sync-WildcardTlsToFleet.ps1
#>
param(
    [switch]$DryRun,
    [string]$SourceNamespace = "korenet",
    [string]$SourceSecret = "korenet-api-wildcard-tls",
    [string]$TargetSecret = "wildcardcloudcert"
)

$ErrorActionPreference = "Stop"

function Test-WildcardCert {
    param([string]$Namespace, [string]$SecretName)
    $json = kubectl get secret $SecretName -n $Namespace -o json 2>$null | ConvertFrom-Json
    if (-not $json) { return $false }
    $crtBytes = [Convert]::FromBase64String($json.data.'tls.crt')
    $crtPem = [Text.Encoding]::UTF8.GetString($crtBytes)
  return ($crtPem -match '\*\.korenet\.cloud' -or $crtPem -match 'CN=\*\.korenet\.cloud')
}

Write-Host "Verifying source secret $SourceNamespace/$SourceSecret ..." -ForegroundColor Cyan
if (-not (Test-WildcardCert -Namespace $SourceNamespace -SecretName $SourceSecret)) {
    throw "Source secret $SourceNamespace/$SourceSecret is missing or not a *.korenet.cloud wildcard."
}

$namespaces = kubectl get ingress -A -o json |
    ConvertFrom-Json |
    Select-Object -ExpandProperty items |
    ForEach-Object { $_.metadata.namespace } |
    Sort-Object -Unique

Write-Host "Target namespaces with ingresses: $($namespaces.Count)" -ForegroundColor Gray

$synced = 0
foreach ($ns in $namespaces) {
    if ($DryRun) {
        Write-Host "[DRY-RUN] would sync $TargetSecret -> $ns" -ForegroundColor Yellow
        $synced++
        continue
    }

    $secretJson = kubectl get secret $SourceSecret -n $SourceNamespace -o json | ConvertFrom-Json
    $secretJson.metadata.namespace = $ns
    $secretJson.metadata.name = $TargetSecret
    $secretJson.metadata.PSObject.Properties.Remove('resourceVersion')
    $secretJson.metadata.PSObject.Properties.Remove('uid')
    $secretJson.metadata.PSObject.Properties.Remove('creationTimestamp')
    if ($secretJson.metadata.annotations) {
        $secretJson.metadata.PSObject.Properties.Remove('annotations')
    }

    $tmp = Join-Path $env:TEMP "kn-wildcard-$ns.json"
    $secretJson | ConvertTo-Json -Depth 20 | Set-Content $tmp -Encoding UTF8
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    kubectl delete secret $TargetSecret -n $ns --ignore-not-found=true *> $null
    kubectl create -f $tmp *> $null
    if ($LASTEXITCODE -ne 0) {
        kubectl replace --force -f $tmp *> $null
        if ($LASTEXITCODE -ne 0) {
            $ErrorActionPreference = $prevEap
            throw "Failed to sync $TargetSecret in $ns"
        }
    }
    $ErrorActionPreference = $prevEap
    Remove-Item $tmp -Force
    Write-Host "Synced $TargetSecret -> $ns" -ForegroundColor Green
    $synced++
}

Write-Host "`nRemoving rogue cert-manager Certificate CRs that overwrite $TargetSecret ..." -ForegroundColor Cyan
$rogue = kubectl get certificate -A -o json | ConvertFrom-Json |
    Select-Object -ExpandProperty items |
    Where-Object {
        $_.spec.secretName -eq $TargetSecret -and
        -not (($_.spec.dnsNames | Where-Object { $_ -eq '*.korenet.cloud' -or $_ -eq 'korenet.cloud' }))
    }

foreach ($cert in $rogue) {
    $ns = $cert.metadata.namespace
    $name = $cert.metadata.name
    if ($DryRun) {
        Write-Host "[DRY-RUN] would delete certificate $ns/$name (dns: $($cert.spec.dnsNames -join ', '))" -ForegroundColor Yellow
    } else {
        kubectl delete certificate $name -n $ns 2>&1 | Out-Null
        Write-Host "Deleted certificate $ns/$name" -ForegroundColor Green
    }
}

Write-Host "`nDone [byte 0x9d] synced $synced namespaces." -ForegroundColor Cyan
