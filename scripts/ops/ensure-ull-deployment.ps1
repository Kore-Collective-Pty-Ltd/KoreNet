# Ensures default/ull is reachable at ull.korenet.svc:80 for blockchain-bridge readiness.
# Root causes addressed: replicas=0, bad image (korenet/ull:latest), missing Service Bus env.
# Requires: kubectl context with access to default namespace.

param(
    [string]$Namespace = "default",
    [string]$Image = "korenetsacr.azurecr.io/korenet-api:sovereign-global-20260521-v6",
    [int]$Replicas = 1,
    [string]$SourceDeploy = "korenet-api"
)

$ErrorActionPreference = "Stop"

function Test-DeploymentReady {
    param([string]$Name)
    $ready = kubectl get deploy $Name -n $Namespace -o jsonpath='{.status.readyReplicas}' 2>$null
    return [int]$ready -ge 1
}

Write-Host "== ULL ensure: namespace=$Namespace image=$Image replicas=$Replicas =="

$ullExists = kubectl get deploy ull -n $Namespace 2>$null
if (-not $ullExists) {
    Write-Error "Deployment ull not found in $Namespace. Run: helm upgrade --install ull Infrastructure/helm/korenet-umbrella/charts/ull -n $Namespace"
}

kubectl scale deployment/ull --replicas=$Replicas -n $Namespace | Out-Null

# Align image with live korenet-api (ULL chart uses the same API binary).
kubectl set image deployment/ull ull=$Image -n $Namespace | Out-Null

# Hydrate env from korenet-api so Service Bus / DB secrets match production enforcement.
$patchPath = Join-Path $env:TEMP "ull-env-from-$SourceDeploy.json"
$source = kubectl get deploy $SourceDeploy -n $Namespace -o json | ConvertFrom-Json
$srcContainer = $source.spec.template.spec.containers[0]
$srcContainer.name = "ull"
$srcContainer.image = $Image
# korenet-api probes may include legacy handler fields; use a clean httpGet-only probe set.
$srcContainer.readinessProbe = @{
    httpGet = @{ path = "/health/ready"; port = 8080; scheme = "HTTP" }
    initialDelaySeconds = 15
    periodSeconds = 5
    timeoutSeconds = 3
    failureThreshold = 6
}
$srcContainer.livenessProbe = @{
    httpGet = @{ path = "/health/live"; port = 8080; scheme = "HTTP" }
    initialDelaySeconds = 30
    periodSeconds = 10
    timeoutSeconds = 3
    failureThreshold = 3
}
@{
    spec = @{
        replicas = $Replicas
        template = @{
            spec = @{
                volumes = $source.spec.template.spec.volumes
                containers = @($srcContainer)
            }
        }
    }
} | ConvertTo-Json -Depth 30 | Set-Content -Path $patchPath -Encoding utf8

kubectl patch deployment ull -n $Namespace --type=strategic --patch-file $patchPath | Out-Null
Remove-Item $patchPath -Force -ErrorAction SilentlyContinue

Write-Host "Waiting for ull pod ready..."
$deadline = (Get-Date).AddMinutes(5)
while ((Get-Date) -lt $deadline) {
    if (Test-DeploymentReady -Name "ull") {
        Write-Host "ULL deployment ready."
        break
    }
    Start-Sleep -Seconds 10
}

kubectl get deploy,svc,pods -l app.kubernetes.io/name=ull -n $Namespace

# In-cluster smoke (optional; requires curl pod or port-forward).
Write-Host "Smoke: kubectl run curl-ull --rm -i --restart=Never -n $Namespace --image=curlimages/curl:8.5.0 -- curl -sf http://ull.$Namespace.svc/health/ready"
