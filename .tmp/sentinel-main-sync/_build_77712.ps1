# Build the 26 modified services to :77.7.12
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:PATH = 'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;C:\Users\BryanMaiden\.azure-kubelogin;' + $env:PATH

$tag = "77.7.12"

# korenet/ prefix images (changed services only)
$korenetsvcPrefix = @(
    "bank-dashboard", "benjii-dashboard", "compliance-dashboard", "customer-portal",
    "exchange-dashboard", "governance-dashboard", "ledger-dashboard", "one-dashboard",
    "sentinel-dashboard", "settlements-dashboard", "verification-portal"
)

# plain prefix images (changed services only)
$plainServices = @(
    "admin-portal", "auth-dashboard", "command-dashboard",
    "dex-dashboard", "elite-bank", "escrow-webhook",
    "gbcc-dashboard", "irr-dashboard", "kip-dashboard",
    "lick-dashboard", "onboarding-portal",
    "superadmin-dashboard", "swift-dashboard", "treasury-dashboard",
    "vault-dashboard"
)

$runIds = @{}

foreach ($svc in $korenetsvcPrefix) {
    $img = "korenet/${svc}:${tag}"
    Write-Host "[SUBMIT] $img"
    $out = az acr build --registry korenetsacr --image $img --file "services/$svc/Dockerfile" "services/$svc" --no-wait 2>&1
    $runId = ($out | Select-String "Queued a build with ID: (\w+)").Matches[0].Groups[1].Value
    if ($runId) { $runIds[$svc] = $runId; Write-Host "  RunID: $runId" }
    else { Write-Host "  WARNING: no run ID captured"; $out | Select-Object -Last 3 | Write-Host }
}

foreach ($svc in $plainServices) {
    $img = "${svc}:${tag}"
    Write-Host "[SUBMIT] $img"
    $out = az acr build --registry korenetsacr --image $img --file "services/$svc/Dockerfile" "services/$svc" --no-wait 2>&1
    $runId = ($out | Select-String "Queued a build with ID: (\w+)").Matches[0].Groups[1].Value
    if ($runId) { $runIds[$svc] = $runId; Write-Host "  RunID: $runId" }
    else { Write-Host "  WARNING: no run ID captured"; $out | Select-Object -Last 3 | Write-Host }
}

Write-Host "`n[BATCH] All $($runIds.Count) builds submitted for tag $tag"
$runIds.GetEnumerator() | Sort-Object Key | ForEach-Object { Write-Host "  $($_.Key) = $($_.Value)" }
$runIds.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" } | Out-File "_acr_batch_77712_runids.txt" -Encoding utf8
Write-Host "Run IDs saved to _acr_batch_77712_runids.txt"
