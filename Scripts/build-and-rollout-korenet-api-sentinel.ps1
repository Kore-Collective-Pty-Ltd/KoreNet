#Requires -Version 7.0
param(
    [string]$Registry = 'korenetsacr',
    [string]$Tag = 'sentinel-remediation-merge-20260614',
    [string[]]$Namespaces = @('default', 'korenet'),
    [string[]]$Deployments = @('korenet-api', 'korenet-korenet-api', 'korenet-akskoreneet-korenet-api'),
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root
$image = "$Registry.azurecr.io/korenet-api:$Tag"

if (-not $SkipBuild) {
    az acr build --registry $Registry --image "korenet-api:$Tag" --file KoreNet.API/Dockerfile .
    if ($LASTEXITCODE -ne 0) { throw "ACR build failed: $image" }
}

foreach ($ns in $Namespaces) {
    foreach ($dep in $Deployments) {
        if (-not (kubectl get deployment $dep -n $ns 2>$null)) { continue }
        $container = kubectl get deployment $dep -n $ns -o jsonpath='{.spec.template.spec.containers[0].name}'
        kubectl set image "deployment/$dep" "$container=$image" -n $ns
        kubectl rollout status "deployment/$dep" -n $ns --timeout=600s
    }
}
Write-Host "API rollout complete: $image" -ForegroundColor Green
