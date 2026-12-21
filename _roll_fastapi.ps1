#Requires -Version 7
# RB-DEPLOY-001 - roll korenet-infrastructure-fastapi to the #6242 merge image.
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'

$env:PATH = "$env:USERPROFILE\.azure-kubectl;$env:USERPROFILE\.azure-kubelogin;$env:PATH"

$ns = 'default'
$deploy = 'korenet-infrastructure-fastapi'
$newImage = 'korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:cd3641befc95'
$correlationId = [guid]::NewGuid().ToString()

Write-Host "  runbookId     = RB-DEPLOY-001"
Write-Host "  correlationId = $correlationId"

$container = kubectl get deploy $deploy -n $ns -o jsonpath='{.spec.template.spec.containers[0].name}' --request-timeout=30s
$prevImage = kubectl get deploy $deploy -n $ns -o jsonpath='{.spec.template.spec.containers[0].image}' --request-timeout=30s
Write-Host "  container     = $container"
Write-Host "  ROLLBACK FROM = $prevImage"
Write-Host "  ROLLING TO    = $newImage"
Write-Host ''

kubectl set image "deploy/$deploy" "$container=$newImage" -n $ns --request-timeout=60s
kubectl annotate "deploy/$deploy" -n $ns `
    "kubernetes.io/change-cause=RB-DEPLOY-001 corr=$correlationId restore Treasury/Fabric/Postgres tool routes (PR #6242)" `
    --overwrite --request-timeout=30s | Out-Null

Write-Host ''
Write-Host '  waiting for rollout...'
kubectl rollout status "deploy/$deploy" -n $ns --timeout=420s

Write-Host ''
kubectl get deploy $deploy -n $ns -o jsonpath='  image={.spec.template.spec.containers[0].image}{"\n"}  ready={.status.readyReplicas}/{.spec.replicas}{"\n"}' --request-timeout=30s
