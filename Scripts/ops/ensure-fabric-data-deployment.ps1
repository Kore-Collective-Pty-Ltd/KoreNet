# Ensures fabric-data gRPC is reachable at fabric-data.<namespace>.svc:50051 for vault/treasury paths.
# Root causes addressed: wrong image (korenet-api instead of fabric-data), crashloop on 7.7.7 tag,
# missing fabric-data Service alias in korenet namespace.
# Requires: kubectl context with access to default and korenet namespaces.
# correlationId: SOV-FIX-VAULT-FABRIC-20260521

param(
    [string]$DefaultNamespace = "default",
    [string]$KorenetNamespace = "korenet",
    [string]$Image = "korenetsacr.azurecr.io/korenet/fabric-data:livefix-20260506-1045",
    [int]$Replicas = 1,
    [string[]]$Deployments = @("fabric-data", "korenet-fabric-data", "korenet-akskoreneet-fabric-data")
)

$ErrorActionPreference = "Stop"

# --- scale-control gate (owner directive) ---------------------------------
# Any scale-down (Replicas < 1) must cite an authenticated human instruction
# artifact: config/scale-control/instructions/<KORENET_SCALE_INSTRUCTION_ID>.json.
if ($Replicas -lt 1) {
    if (-not $env:KORENET_SCALE_INSTRUCTION_ID) {
        throw "KORENET_SCALE_INSTRUCTION_ID is required — scale-down needs an authenticated human instruction"
    }
    $gate = Join-Path $PSScriptRoot "..\..\Scripts\scale_instruction_gate.py"
    python $gate $env:KORENET_SCALE_INSTRUCTION_ID | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "scale-control instruction rejected or expired" }
}
# --------------------------------------------------------------------------

function Test-DeploymentReady {
    param([string]$Name, [string]$Namespace)
    $ready = kubectl get deploy $Name -n $Namespace -o jsonpath='{.status.readyReplicas}' 2>$null
    return [int]$ready -ge 1
}

function Test-FabricGrpc {
    param([string]$Target, [string]$Namespace)
    $job = kubectl run "grpc-fabric-smoke-$(Get-Random)" --rm -i --restart=Never -n $Namespace `
        --image=fullstorydev/grpcurl:latest -- `
        -plaintext $Target list 2>&1
    return ($LASTEXITCODE -eq 0) -and ($job -match "fabricdata.FabricData")
}

Write-Host "== Fabric-data ensure: image=$Image replicas=$Replicas =="

foreach ($deploy in $Deployments) {
    $ns = if ($deploy -match "akskoreneet") { $KorenetNamespace } else { $DefaultNamespace }
    $exists = kubectl get deploy $deploy -n $ns 2>$null
    if (-not $exists) {
        Write-Warning "Skipping missing deployment $deploy in $ns"
        continue
    }
    $container = kubectl get deploy $deploy -n $ns -o jsonpath='{.spec.template.spec.containers[0].name}'
    Write-Host "Patch $ns/$deploy container=$container -> $Image"
    kubectl scale deployment/$deploy --replicas=$Replicas -n $ns | Out-Null
    kubectl set image deployment/$deploy ${container}=$Image -n $ns | Out-Null
}

Write-Host "Waiting for default/fabric-data ready..."
$deadline = (Get-Date).AddMinutes(5)
while ((Get-Date) -lt $deadline) {
    if (Test-DeploymentReady -Name "fabric-data" -Namespace $DefaultNamespace) { break }
    Start-Sleep -Seconds 10
}
if (-not (Test-DeploymentReady -Name "fabric-data" -Namespace $DefaultNamespace)) {
    Write-Error "fabric-data not ready in $DefaultNamespace"
}

# Korenet namespace alias: fabric-data.korenet.svc -> default/fabric-data (API env uses this DNS).
$aliasYaml = @"
apiVersion: v1
kind: Service
metadata:
  name: fabric-data
  namespace: $KorenetNamespace
  labels:
    app.kubernetes.io/component: fabric-data-alias
    correlationId: SOV-FIX-VAULT-FABRIC-20260521
spec:
  type: ExternalName
  externalName: fabric-data.$DefaultNamespace.svc.cluster.local
  ports:
  - name: grpc
    port: 50051
    protocol: TCP
  - name: http
    port: 8080
    protocol: TCP
"@
$aliasPath = Join-Path $env:TEMP "fabric-data-alias-$KorenetNamespace.yaml"
$aliasYaml | Set-Content -Path $aliasPath -Encoding utf8
kubectl apply -f $aliasPath | Out-Null
Remove-Item $aliasPath -Force -ErrorAction SilentlyContinue

kubectl get deploy,svc,pods -n $DefaultNamespace -l app=fabric-data 2>$null
kubectl get deploy,svc -n $KorenetNamespace | Select-String fabric

$defaultTarget = "fabric-data.$DefaultNamespace.svc.cluster.local:50051"
Write-Host "Smoke gRPC: $defaultTarget"
if (Test-FabricGrpc -Target $defaultTarget -Namespace $DefaultNamespace) {
    Write-Host "PASS: fabric-data gRPC services listed."
} else {
    Write-Warning "FAIL: gRPC smoke to $defaultTarget"
}

Write-Host "API smoke: curl -s https://api.korenet.cloud/api/vault/<vaultId>/aggregated-balance"
Write-Host "Expect application errors (e.g. Vault not found), NOT Connection refused."
