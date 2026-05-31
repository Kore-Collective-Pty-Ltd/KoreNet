# Rollout-only script - kubectl set image for all security-header services
# Fix: PATH includes az CLI wbin so kubelogin AzureCLICredential can find az

$ErrorActionPreference = "Continue"
$Tag       = "77.7.8"
$Namespace = "default"

$kubectl   = "C:\Users\BryanMaiden\.azure-kubectl\kubectl.exe"
$kubelogin = "C:\Users\BryanMaiden\.azure-kubelogin\kubelogin.exe"

# PATH must include BOTH kubelogin dir AND az CLI wbin so kubelogin can invoke az
$env:PATH = "C:\Users\BryanMaiden\.azure-kubelogin;C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;" + $env:PATH

Write-Host "[CONTEXT] $( & $kubectl config current-context 2>&1 )"

# Convert kubeconfig so az CLI token is used
& $kubelogin convert-kubeconfig -l azurecli 2>&1
Write-Host "[KUBELOGIN] kubeconfig converted"

function Set-K8sImage {
    param([string]$Deploy, [string]$Container, [string]$Image)
    $full = "korenetsacr.azurecr.io/$Image`:$Tag"
    Write-Host "[DEPLOY] $Deploy -> $full"
    & $kubectl set image deployment/$Deploy "$Container=$full" -n $Namespace 2>&1
    if ($LASTEXITCODE -eq 0) { Write-Host "[OK] $Deploy" } else { Write-Warning "[FAIL] $Deploy" }
}

# 24 Flask services
Set-K8sImage -Deploy "auth-dashboard"        -Container "auth-dashboard"        -Image "auth-dashboard"
Set-K8sImage -Deploy "bank-dashboard"        -Container "bank-dashboard"        -Image "korenet/bank-dashboard"
Set-K8sImage -Deploy "benjii-dashboard"      -Container "benjii-dashboard"      -Image "korenet/benjii-dashboard"
Set-K8sImage -Deploy "command-dashboard"     -Container "command-dashboard"     -Image "command-dashboard"
Set-K8sImage -Deploy "compliance-dashboard"  -Container "compliance-dashboard"  -Image "korenet/compliance-dashboard"
Set-K8sImage -Deploy "crm-portal"            -Container "crm-portal"            -Image "crm-portal"
Set-K8sImage -Deploy "customer-portal"       -Container "customer-portal"       -Image "korenet/customer-portal"
Set-K8sImage -Deploy "dex-dashboard"         -Container "dex-dashboard"         -Image "korenet/dex-dashboard"
Set-K8sImage -Deploy "elite-bank"            -Container "elite-bank"            -Image "elite-bank"
Set-K8sImage -Deploy "escrow-webhook"        -Container "escrow-webhook"        -Image "escrow-webhook"
Set-K8sImage -Deploy "exchange-dashboard"    -Container "exchange-dashboard"    -Image "korenet/exchange-dashboard"
Set-K8sImage -Deploy "gbcc-dashboard"        -Container "gbcc-dashboard"        -Image "gbcc-dashboard"
Set-K8sImage -Deploy "governance-dashboard"  -Container "governance-dashboard"  -Image "korenet/governance-dashboard"
Set-K8sImage -Deploy "ledger-dashboard"      -Container "ledger-dashboard"      -Image "korenet/ledger-dashboard"
Set-K8sImage -Deploy "lick-dashboard"        -Container "lick-dashboard"        -Image "lick-dashboard"
Set-K8sImage -Deploy "ncd-portal"            -Container "ncd-portal"            -Image "ncd-portal"
Set-K8sImage -Deploy "onboarding-portal"     -Container "onboarding-portal"     -Image "onboarding-portal"
Set-K8sImage -Deploy "one-dashboard"         -Container "one-dashboard"         -Image "korenet/one-dashboard"
Set-K8sImage -Deploy "sentinel-dashboard"    -Container "sentinel-dashboard"    -Image "korenet/sentinel-dashboard"
Set-K8sImage -Deploy "settlements-dashboard" -Container "settlements-dashboard" -Image "korenet/settlements-dashboard"
Set-K8sImage -Deploy "superadmin-dashboard"  -Container "superadmin-dashboard"  -Image "superadmin-dashboard"
Set-K8sImage -Deploy "swift-dashboard"       -Container "swift-dashboard"       -Image "swift-dashboard"
Set-K8sImage -Deploy "treasury-dashboard"    -Container "treasury-dashboard"    -Image "treasury-dashboard"
Set-K8sImage -Deploy "verification-portal"   -Container "verification-portal"   -Image "korenet/verification-portal"

# .NET services
Set-K8sImage -Deploy "korenet-api"                -Container "korenet-api"                -Image "korenet/api"
Set-K8sImage -Deploy "korenet-korenet-api"         -Container "korenet-api"                -Image "korenet/api"
Set-K8sImage -Deploy "cardmanagementportal"        -Container "cardmanagementportal"        -Image "cardmanagementportal"
Set-K8sImage -Deploy "sentinelwebapi"              -Container "sentinelwebapi"              -Image "sentinelwebapi"
Set-K8sImage -Deploy "sentinel"                    -Container "sentinel"                    -Image "korenet/sentinel/api"
Set-K8sImage -Deploy "omegaomega-korenet-portal"   -Container "omegaomega-korenet-portal"   -Image "omegaomega-korenet-portal"
Set-K8sImage -Deploy "sentinel-omniview"           -Container "sentinel-omniview"           -Image "korenet/sentinel-omniview"

Write-Host ""
Write-Host "[DONE] All kubectl set-image commands issued."