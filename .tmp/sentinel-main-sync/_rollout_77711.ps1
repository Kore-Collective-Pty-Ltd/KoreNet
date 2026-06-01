# Rollout all 31 services to :77.7.11
# Run after building all images in ACR

$env:PATH = 'C:\Users\BryanMaiden\.azure-kubelogin;C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;' + $env:PATH
kubelogin convert-kubeconfig -l azurecli 2>&1 | Out-Null

$tag = "77.7.11"
$acr = "korenetsacr.azurecr.io"
$ns = "default"

# [deployment-name, container-name, image-path]
$services = @(
    # korenet/ prefix images
    @("bank-dashboard",       "bank-dashboard",       "korenet/bank-dashboard"),
    @("benjii-dashboard",     "benjii-dashboard",     "korenet/benjii-dashboard"),
    @("compliance-dashboard", "compliance-dashboard", "korenet/compliance-dashboard"),
    @("customer-portal",      "customer-portal",      "korenet/customer-portal"),
    @("exchange-dashboard",   "exchange-dashboard",   "korenet/exchange-dashboard"),
    @("governance-dashboard", "governance-dashboard", "korenet/governance-dashboard"),
    @("ledger-dashboard",     "ledger-dashboard",     "korenet/ledger-dashboard"),
    @("one-dashboard",        "one-dashboard",        "korenet/one-dashboard"),
    @("sentinel-dashboard",   "sentinel-dashboard",   "korenet/sentinel-dashboard"),
    @("settlements-dashboard","settlements-dashboard","korenet/settlements-dashboard"),
    @("verification-portal",  "verification-portal",  "korenet/verification-portal"),
    # plain prefix images
    @("admin-portal",               "admin-portal",               "admin-portal"),
    @("aile-dashboard",             "aile-dashboard",             "aile-dashboard"),
    @("auth-dashboard",             "auth-dashboard",             "auth-dashboard"),
    @("command-dashboard",          "command-dashboard",          "command-dashboard"),
    @("crm-portal",                 "crm-portal",                 "crm-portal"),
    @("dex-dashboard",              "dex-dashboard",              "dex-dashboard"),
    @("ecostress-lab",              "ecostress-lab",              "ecostress-lab"),
    @("elite-bank",                 "elite-bank",                 "elite-bank"),
    @("escrow-webhook",             "escrow-webhook",             "escrow-webhook"),
    @("gbcc-dashboard",             "gbcc-dashboard",             "gbcc-dashboard"),
    @("irr-dashboard",              "irr-dashboard",              "irr-dashboard"),
    @("kip-dashboard",              "kip-dashboard",              "kip-dashboard"),
    @("lick-dashboard",             "lick-dashboard",             "lick-dashboard"),
    @("ncd-portal",                 "ncd-portal",                 "ncd-portal"),
    @("onboarding-portal",          "onboarding-portal",          "onboarding-portal"),
    @("overdraft-dashboard",        "overdraft-dashboard",        "overdraft-dashboard"),
    @("korenet-superadmin-dashboard","superadmin-dashboard",      "superadmin-dashboard"),
    @("swift-dashboard",            "swift-dashboard",            "swift-dashboard"),
    @("treasury-dashboard",         "treasury-dashboard",         "treasury-dashboard"),
    @("vault-dashboard",            "vault-dashboard",            "vault-dashboard")
)

$success = 0; $errors = @()

foreach ($svc in $services) {
    $dep = $svc[0]; $container = $svc[1]; $imgPath = $svc[2]
    $fullImage = "${acr}/${imgPath}:${tag}"
    Write-Host "[ROLLOUT] $dep -> $fullImage"
    $out = kubectl set image deployment/$dep "${container}=${fullImage}" -n $ns 2>&1
    if ($LASTEXITCODE -eq 0) {
        $success++
        Write-Host "  OK"
    } else {
        $errors += $dep
        Write-Host "  ERROR: $out"
    }
}

Write-Host "`n=== ROLLOUT SUMMARY ==="
Write-Host "Success: $success / $($services.Count)"
if ($errors.Count -gt 0) {
    Write-Host "Errors: $($errors -join ', ')"
} else {
    Write-Host "All deployments updated successfully!"
}
