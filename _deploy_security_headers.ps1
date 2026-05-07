# Security Headers Deploy Script
# Builds new ACR images + rolls out all services that had security headers added
# Run from: PowerShell -ExecutionPolicy Bypass -File _deploy_security_headers.ps1

$ErrorActionPreference = "Continue"
$Registry  = "korenetsacr"
$Tag       = "77.7.8"
$Namespace = "default"
$Root      = Split-Path $MyInvocation.MyCommand.Path

# Absolute paths for tools not in PATH
$az        = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
$kubectl   = "C:\Users\BryanMaiden\.azure-kubectl\kubectl.exe"
$kubelogin = "C:\Users\BryanMaiden\.azure-kubelogin\kubelogin.exe"

# Inject kubelogin into PATH so kubectl can find it
$env:PATH = "C:\Users\BryanMaiden\.azure-kubelogin;$env:PATH"

# Confirm cluster context
$ctx = & $kubectl config current-context 2>&1
Write-Host "[CONTEXT] $ctx"

# Convert kubeconfig to use az credential
& $kubelogin convert-kubeconfig -l azurecli 2>&1 | Out-Null

function Build-Image {
    param([string]$Image, [string]$Dockerfile, [string]$Context)
    Write-Host ""
    Write-Host "[BUILD] $Image`:$Tag"
    & $az acr build --registry $Registry `
        --image "$Image`:$Tag" `
        -f "$Dockerfile" `
        "$Context" 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "[ERROR] Build failed for $Image (exit $LASTEXITCODE)"
    } else {
        Write-Host "[OK] $Image`:$Tag built"
    }
}

function Rollout-Service {
    param([string]$Deployment, [string]$Container, [string]$Image)
    $full = "korenetsacr.azurecr.io/$Image`:$Tag"
    Write-Host ""
    Write-Host "[DEPLOY] $Deployment -> $full"
    & $kubectl set image deployment/$Deployment `
        "$Container=$full" `
        -n $Namespace 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "[ERROR] set-image failed for $Deployment (exit $LASTEXITCODE)"
    } else {
        Write-Host "[OK] $Deployment image updated"
    }
}

# =============================================================================
# SECTION 1 - Flask / Python Dashboard Services (24 services)
# =============================================================================
Write-Host ""
Write-Host "=== Flask Dashboard Builds ==="

$FlaskServices = @(
    @{ Dir="auth-dashboard";        Image="auth-dashboard";                  Deploy="auth-dashboard";        Container="auth-dashboard" },
    @{ Dir="bank-dashboard";        Image="korenet/bank-dashboard";          Deploy="bank-dashboard";        Container="bank-dashboard" },
    @{ Dir="benjii-dashboard";      Image="korenet/benjii-dashboard";        Deploy="benjii-dashboard";      Container="benjii-dashboard" },
    @{ Dir="command-dashboard";     Image="command-dashboard";               Deploy="command-dashboard";     Container="command-dashboard" },
    @{ Dir="compliance-dashboard";  Image="korenet/compliance-dashboard";    Deploy="compliance-dashboard";  Container="compliance-dashboard" },
    @{ Dir="crm-portal";            Image="crm-portal";                      Deploy="crm-portal";            Container="crm-portal" },
    @{ Dir="customer-portal";       Image="korenet/customer-portal";         Deploy="customer-portal";       Container="customer-portal" },
    @{ Dir="dex-dashboard";         Image="korenet/dex-dashboard";           Deploy="dex-dashboard";         Container="dex-dashboard" },
    @{ Dir="elite-bank";            Image="elite-bank";                      Deploy="elite-bank";            Container="elite-bank" },
    @{ Dir="escrow-webhook";        Image="escrow-webhook";                  Deploy="escrow-webhook";        Container="escrow-webhook" },
    @{ Dir="exchange-dashboard";    Image="korenet/exchange-dashboard";      Deploy="exchange-dashboard";    Container="exchange-dashboard" },
    @{ Dir="gbcc-dashboard";        Image="gbcc-dashboard";                  Deploy="gbcc-dashboard";        Container="gbcc-dashboard" },
    @{ Dir="governance-dashboard";  Image="korenet/governance-dashboard";    Deploy="governance-dashboard";  Container="governance-dashboard" },
    @{ Dir="ledger-dashboard";      Image="korenet/ledger-dashboard";        Deploy="ledger-dashboard";      Container="ledger-dashboard" },
    @{ Dir="lick-dashboard";        Image="lick-dashboard";                  Deploy="lick-dashboard";        Container="lick-dashboard" },
    @{ Dir="ncd-portal";            Image="ncd-portal";                      Deploy="ncd-portal";            Container="ncd-portal" },
    @{ Dir="onboarding-portal";     Image="onboarding-portal";               Deploy="onboarding-portal";     Container="onboarding-portal" },
    @{ Dir="one-dashboard";         Image="korenet/one-dashboard";           Deploy="one-dashboard";         Container="one-dashboard" },
    @{ Dir="sentinel-dashboard";    Image="korenet/sentinel-dashboard";      Deploy="sentinel-dashboard";    Container="sentinel-dashboard" },
    @{ Dir="settlements-dashboard"; Image="korenet/settlements-dashboard";   Deploy="settlements-dashboard"; Container="settlements-dashboard" },
    @{ Dir="superadmin-dashboard";  Image="superadmin-dashboard";            Deploy="superadmin-dashboard";  Container="superadmin-dashboard" },
    @{ Dir="swift-dashboard";       Image="swift-dashboard";                 Deploy="swift-dashboard";       Container="swift-dashboard" },
    @{ Dir="treasury-dashboard";    Image="treasury-dashboard";              Deploy="treasury-dashboard";    Container="treasury-dashboard" },
    @{ Dir="verification-portal";   Image="korenet/verification-portal";     Deploy="verification-portal";   Container="verification-portal" }
)

foreach ($svc in $FlaskServices) {
    $dockerfilePath = "$Root\services\$($svc.Dir)\Dockerfile"
    $contextPath    = "$Root\services\$($svc.Dir)"
    Build-Image -Image $svc.Image -Dockerfile $dockerfilePath -Context $contextPath
}

# =============================================================================
# SECTION 2 - ASP.NET Core / Blazor Services
# =============================================================================
Write-Host ""
Write-Host "=== ASP.NET Core / Blazor Builds ==="

Build-Image -Image "korenet/api"              -Dockerfile "$Root\KoreNet.API\Dockerfile"                                    -Context "$Root"
Build-Image -Image "cardmanagementportal"     -Dockerfile "$Root\CardManagementPortal.Module\Dockerfile"                    -Context "$Root"
Build-Image -Image "sentinelwebapi"           -Dockerfile "$Root\SentinelWebApi\Dockerfile"                                 -Context "$Root"
Build-Image -Image "korenet/sentinel/api"     -Dockerfile "$Root\Sentinel\API\Dockerfile"                                   -Context "$Root"
Build-Image -Image "omegaomega-korenet-portal"-Dockerfile "$Root\OmegaOmega.KoreNet.PortalModule\deploy\docker\Dockerfile"  -Context "$Root"
Build-Image -Image "korenet/sentinel-omniview"-Dockerfile "$Root\services\sentinel-omniview\Dockerfile"                     -Context "$Root\services\sentinel-omniview"

# =============================================================================
# SECTION 3 - Kubernetes Rollouts (Flask services)
# =============================================================================
Write-Host ""
Write-Host "=== Kubernetes Rollouts - Flask ==="

foreach ($svc in $FlaskServices) {
    Rollout-Service -Deployment $svc.Deploy -Container $svc.Container -Image $svc.Image
}

# =============================================================================
# SECTION 4 - Kubernetes Rollouts (.NET services)
# =============================================================================
Write-Host ""
Write-Host "=== Kubernetes Rollouts - .NET ==="

Rollout-Service -Deployment "korenet-api"               -Container "korenet-api"               -Image "korenet/api"
Rollout-Service -Deployment "korenet-korenet-api"        -Container "korenet-api"               -Image "korenet/api"
Rollout-Service -Deployment "cardmanagementportal"       -Container "cardmanagementportal"       -Image "cardmanagementportal"
Rollout-Service -Deployment "sentinelwebapi"             -Container "sentinelwebapi"             -Image "sentinelwebapi"
Rollout-Service -Deployment "sentinel"                   -Container "sentinel"                   -Image "korenet/sentinel/api"
Rollout-Service -Deployment "omegaomega-korenet-portal"  -Container "omegaomega-korenet-portal"  -Image "omegaomega-korenet-portal"
Rollout-Service -Deployment "sentinel-omniview"          -Container "sentinel-omniview"          -Image "korenet/sentinel-omniview"

# =============================================================================
# SECTION 5 - Rollout Status Check
# =============================================================================
Write-Host ""
Write-Host "=== Rollout Status ==="

$allDeployments = ($FlaskServices | ForEach-Object { $_.Deploy }) + @(
    "korenet-api", "korenet-korenet-api",
    "cardmanagementportal", "sentinelwebapi", "sentinel",
    "omegaomega-korenet-portal", "sentinel-omniview"
)

foreach ($dep in $allDeployments) {
    $status = & $kubectl rollout status deployment/$dep -n $Namespace --timeout=120s 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[READY] $dep"
    } else {
        Write-Warning "[PENDING] $dep - $status"
    }
}

Write-Host ""
Write-Host "[DONE] Security headers deploy complete."