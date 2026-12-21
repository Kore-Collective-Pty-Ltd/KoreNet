param(
  [Parameter(Mandatory = $true)]
  [string]$AcrName,

  [Parameter(Mandatory = $false)]
  [string]$ImageTag = "latest",

  [Parameter(Mandatory = $false)]
  [string]$M365ClientId = "",

  [Parameter(Mandatory = $false)]
  [string]$M365TenantId = "common"
)

$ErrorActionPreference = "Stop"

function Assert-LastExitCode {
  param(
    [string]$Step
  )

  if ($LASTEXITCODE -ne 0) {
    throw "$Step failed with exit code $LASTEXITCODE"
  }
}

$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendPath = Join-Path $repoRoot "backend"
$frontendPath = Join-Path $repoRoot "frontend"
$aksPath = Join-Path $repoRoot "aks"

$acrLoginServer = "$AcrName.azurecr.io"
$backendImage = "$acrLoginServer/dragon-crown-backend:$ImageTag"
$frontendImage = "$acrLoginServer/dragon-crown-frontend:$ImageTag"

Write-Host "Building backend image: $backendImage"
docker build -t $backendImage $backendPath
Assert-LastExitCode "Backend docker build"

Write-Host "Building frontend image: $frontendImage"
docker build -t $frontendImage `
  --build-arg REACT_APP_API_URL="https://dc.korenet.cloud" `
  --build-arg REACT_APP_M365_CLIENT_ID="$M365ClientId" `
  --build-arg REACT_APP_M365_TENANT_ID="$M365TenantId" `
  --build-arg REACT_APP_M365_REDIRECT_URI="https://dc.korenet.cloud/auth/callback" `
  $frontendPath
Assert-LastExitCode "Frontend docker build"

Write-Host "Pushing images to ACR..."
docker push $backendImage
Assert-LastExitCode "Backend docker push"
docker push $frontendImage
Assert-LastExitCode "Frontend docker push"

Write-Host "Patching AKS manifests with target images"
(Get-Content (Join-Path $aksPath "backend-deployment.yaml")) `
  -replace '^\s*image:\s*.*dragon-crown-backend:[^\s]+', "          image: $backendImage" | `
  Set-Content (Join-Path $aksPath "backend-deployment.yaml")

(Get-Content (Join-Path $aksPath "frontend-deployment.yaml")) `
  -replace '^\s*image:\s*.*dragon-crown-frontend:[^\s]+', "          image: $frontendImage" | `
  Set-Content (Join-Path $aksPath "frontend-deployment.yaml")

Write-Host "Applying AKS manifests"
kubectl apply -f (Join-Path $aksPath "namespace.yaml")
Assert-LastExitCode "Namespace apply"

if (Test-Path (Join-Path $aksPath "secret.yaml")) {
  kubectl apply -f (Join-Path $aksPath "secret.yaml")
  Assert-LastExitCode "Secret apply"
}
else {
  Write-Warning "No aks/secret.yaml found. Copy aks/secret.example.yaml to aks/secret.yaml and set values before first deploy."
}

kubectl apply -k $aksPath
Assert-LastExitCode "Kustomize apply"

Write-Host "Waiting for rollout..."
kubectl rollout status deployment/dragon-crown-backend -n dragon-crown --timeout=180s
Assert-LastExitCode "Backend rollout"
kubectl rollout status deployment/dragon-crown-frontend -n dragon-crown --timeout=180s
Assert-LastExitCode "Frontend rollout"

Write-Host "Done. Check ingress and DNS for https://dc.korenet.cloud"
