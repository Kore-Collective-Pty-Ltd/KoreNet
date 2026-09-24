#Requires -Version 7.0
<#
.SYNOPSIS
  Apply sovereign zero-trust ingress annotations and M365 portal env across AKS.
#>
param(
    [switch]$SkipIngressPatch,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

function Test-HttpStatus {
    param([string]$Url)
    try {
        $resp = Invoke-WebRequest -Uri $Url -Method GET -MaximumRedirection 0 -SkipHttpErrorCheck -TimeoutSec 30
        return @{ ok = ($resp.StatusCode -lt 500); status = $resp.StatusCode }
    } catch {
        return @{ ok = $false; status = $_.Exception.Message }
    }
}

Write-Host "`n=== Ensure cluster zero-trust + M365 ===" -ForegroundColor Cyan

if (-not $SkipIngressPatch) {
    Write-Host "`n[1/4] Patching ingress zero-trust annotations..." -ForegroundColor Yellow
    $patchArgs = @()
    if ($DryRun) { $patchArgs += "-DryRun" }
    & (Join-Path $Root "k8s/Patch-AllIngressesZeroTrust.ps1") @patchArgs
    if ($LASTEXITCODE -ne 0) { throw "Ingress patch failed" }
}

Write-Host "`n[2/4] Applying M365 portal env + admin config..." -ForegroundColor Yellow
$m365Patch = Join-Path $Root "_cluster_patches/portal-m365-zero-trust-env.json"
$adminCfg = Join-Path $Root "_cluster_patches/admin-portal-config.json"

kubectl create configmap korenet-admin-portal-config `
    --from-file=config.json=$adminCfg `
    -n default --dry-run=client -o yaml | kubectl apply -f -

$portalDeployments = @(
    "crm-portal",
    "korenet-banking",
    "korenet-admin-portal",
    "bank-dashboard",
    "admin-portal",
    "banking",
    "settlements-dashboard",
    "treasury-dashboard",
    "ledger-dashboard",
    "exchange-dashboard"
)
$portalStatefulSets = @("ncd-portal")

foreach ($dep in $portalDeployments) {
    $null = kubectl get deployment $dep -n default 2>$null
    if ($LASTEXITCODE -ne 0) { continue }
    Write-Host "  M365 env -> deployment/$dep" -ForegroundColor Gray
    kubectl patch deployment $dep -n default --type=json --patch-file $m365Patch 2>$null
}
foreach ($sts in $portalStatefulSets) {
    $null = kubectl get statefulset $sts -n default 2>$null
    if ($LASTEXITCODE -ne 0) { continue }
    Write-Host "  M365 env -> statefulset/$sts" -ForegroundColor Gray
    kubectl patch statefulset $sts -n default --type=json --patch-file $m365Patch 2>$null
}

Write-Host "`n[3/4] Rolling portal workloads..." -ForegroundColor Yellow
foreach ($dep in $portalDeployments) {
    $null = kubectl get deployment $dep -n default 2>$null
    if ($LASTEXITCODE -ne 0) { continue }
    kubectl rollout restart deployment/$dep -n default | Out-Null
}
foreach ($sts in $portalStatefulSets) {
    $null = kubectl get statefulset $sts -n default 2>$null
    if ($LASTEXITCODE -ne 0) { continue }
    kubectl rollout restart statefulset/$sts -n default | Out-Null
}
foreach ($dep in @("crm-portal", "korenet-banking", "korenet-admin-portal", "ncd-portal")) {
    if ($dep -eq "ncd-portal") {
        $null = kubectl get statefulset $dep -n default 2>$null
        if ($LASTEXITCODE -ne 0) { continue }
        kubectl rollout status statefulset/$dep -n default --timeout=300s
        continue
    }
    $null = kubectl get deployment $dep -n default 2>$null
    if ($LASTEXITCODE -ne 0) { continue }
    kubectl rollout status deployment/$dep -n default --timeout=300s
}

Write-Host "`n[4/4] Probes..." -ForegroundColor Yellow
$validate = kubectl run ("zt-probe-{0}" -f (Get-Random)) -n default --rm -i --restart=Never `
    --image=curlimages/curl:8.5.0 --command -- `
    curl -sS -o /dev/null -w "%{http_code}" `
    http://korenet-api.default.svc.cluster.local:8080/api/v1/fleet/zero-trust/validate 2>$null
Write-Host "  fleet/zero-trust/validate (in-cluster): $validate"

$sites = @(
    @{ name = "CRM M365 login"; url = "https://crm.korenet.cloud/auth/login/m365" },
    @{ name = "Banking portal"; url = "https://banking.korenet.cloud/health" },
    @{ name = "Banking M365 auth"; url = "https://banking.korenet.cloud/auth/status" },
    @{ name = "Banking portal handoff"; url = "https://banking.korenet.cloud/auth/portal-handoff" },
    @{ name = "Admin portal"; url = "https://admin.korenet.cloud/health" },
    @{ name = "Bank dashboard"; url = "https://bank.korenet.cloud/health" },
    @{ name = "NCD portal"; url = "https://ncd.korenet.cloud/health" },
    @{ name = "NCD M365 login"; url = "https://ncd.korenet.cloud/auth/login/m365" },
    @{ name = "API health"; url = "https://api.korenet.cloud/health" },
    @{ name = "Bank API health"; url = "https://bank-api.korenet.cloud/health" }
)
foreach ($s in $sites) {
    $r = Test-HttpStatus -Url $s.url
    $color = if ($r.ok) { "Green" } else { "Yellow" }
    Write-Host ("  {0}: HTTP {1}" -f $s.name, $r.status) -ForegroundColor $color
}

Write-Host "`nZero-trust + M365 alignment complete." -ForegroundColor Green
