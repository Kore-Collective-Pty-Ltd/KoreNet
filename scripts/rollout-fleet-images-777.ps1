# Roll fleet + dedicated module deployments to tag 7.7.7 after ACR builds succeed.
# Run from repo root: .\Scripts\rollout-fleet-images-777.ps1
param(
    [string]$Tag = "7.7.7",
    [string]$Registry = "korenetsacr.azurecr.io",
    [switch]$Wait
)

$ErrorActionPreference = "Stop"

$targets = @(
    @{ Namespace = "korenet-life"; Deployment = "bryan-module"; Image = "bryan-module" },
    @{ Namespace = "korenet-life"; Deployment = "laura-module"; Image = "laura-module" },
    @{ Namespace = "korenet-life"; Deployment = "life-orchestrator"; Image = "life-orchestrator" },
    @{ Namespace = "kore-continuity"; Deployment = "eternal-dragon"; Image = "eternal-dragon" },
    @{ Namespace = "kore-gateway"; Deployment = "eternal-gateway"; Image = "eternal-gateway" },
    @{ Namespace = "kore-settlement"; Deployment = "fastpass"; Image = "fastpass" },
    @{ Namespace = "default"; Deployment = "ull"; Image = "ull-module" },
    @{ Namespace = "default"; Deployment = "korenation"; Image = "korenation-module" },
    @{ Namespace = "default"; Deployment = "koreiso20022"; Image = "koreiso20022-module" },
    @{ Namespace = "default"; Deployment = "banking-module"; Image = "banking-module" },
    @{ Namespace = "default"; Deployment = "livinci-orchestrator"; Image = "livinci-orchestrator" }
)

Write-Host "Rolling fleet targets to ${Registry}/*:${Tag}" -ForegroundColor Cyan

foreach ($t in $targets) {
    $fullImage = "${Registry}/$($t.Image):${Tag}"
    $exists = kubectl get deploy $t.Deployment -n $t.Namespace --ignore-not-found -o name 2>$null
    if (-not $exists) {
        Write-Host "SKIP (missing): $($t.Namespace)/$($t.Deployment)" -ForegroundColor Yellow
        continue
    }

    $container = kubectl get deploy $t.Deployment -n $t.Namespace -o jsonpath='{.spec.template.spec.containers[0].name}' 2>$null
    if (-not $container) { $container = $t.Deployment }

    Write-Host "PATCH: $($t.Namespace)/$($t.Deployment) -> $fullImage" -ForegroundColor Green
    kubectl set image "deployment/$($t.Deployment)" "${container}=${fullImage}" -n $t.Namespace | Out-Null

    if ($Wait) {
        kubectl rollout status "deployment/$($t.Deployment)" -n $t.Namespace --timeout=300s
    }
}

Write-Host "`nDone. Verify:" -ForegroundColor Cyan
Write-Host "  kubectl get deploy -A | findstr /i `"bryan laura life eternal fastpass ull korenation koreiso`""
