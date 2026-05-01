$orphans = @(
"acquisition-bond","bank-dashboard","bank-onboarding","bank-onboarding-enhanced",
"benjii-dashboard","blockchain-monitor","card-pairing-portal","cardportal",
"cards-portal","command-dashboard","compliance-dashboard","configmap-governance",
"cqo","cryptohostservice-module","dex-dashboard","exchange-dashboard",
"frontend-server","gbcc","genesis-reconcile","globalmesh-dashboard",
"grandmaster","inspectorgadget","international-receptors","itt-dashboard",
"jpm","jpm-primeval-source","kma","kore-jpm-callback-unifier",
"kore-jpm-gateway-v2","kore-jpm-ledger-oracle","kore-jpm-liquidity-turbine",
"kore-jpm-regulator-hologram","kore-jpm-simulator-multiverse","kore-jpm-visibility-godmode",
"korecard","korecardorchestrator","korechain-validators","koreiso20022",
"korenet","korenet-data","koreswiftnet","kors-golive",
"ledger-dashboard","lickcli","licksovereign","module-registry",
"omegaomega-korenet-portal","omniview","onboarding-portal","one-dashboard",
"orchestration","pay-recon","paylockx-monitor","rail-maturity-scoring",
"rails-provisioning","regulatory-gateway","reporting-platform","sentinel-chat",
"sentinel-dashboard","sentinel-krpt-api","sentinel-live-monitor","sentinel-omniview",
"sentinelcli","settlements-dashboard","sre-monitoring","tenant-identity",
"tenant-provisioning","universal-settlement"
)

$hasCounterpart = @()
$noCounterpart = @()

foreach ($name in $orphans) {
    $prefixedName = "korenet-akskoreneet-$name"
    $exists = kubectl get deployment $prefixedName -n korenet --ignore-not-found 2>&1
    if ($exists -and $exists -notmatch "Error" -and $exists.Trim() -ne "") {
        $hasCounterpart += $name
    } else {
        $noCounterpart += $name
    }
}

Write-Host "=== HAS korenet-akskoreneet-* counterpart (SAFE TO DELETE) ==="
$hasCounterpart | ForEach-Object { Write-Host "  $_" }
Write-Host ""
Write-Host "=== NO korenet-akskoreneet-* counterpart (NEEDS INVESTIGATION) ==="
$noCounterpart | ForEach-Object { Write-Host "  $_" }
Write-Host ""
Write-Host "Safe to delete: $($hasCounterpart.Count)"
Write-Host "Needs investigation: $($noCounterpart.Count)"
