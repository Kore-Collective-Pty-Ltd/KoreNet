# Build all 31 Flask services to :77.7.11 using --no-wait for parallelism
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:PATH = 'C:\Users\BryanMaiden\.azure-kubelogin;C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;' + $env:PATH

$tag = "77.7.11"

# Services that use korenet/ prefix in ACR
$korenetsvcPrefix = @(
    "bank-dashboard", "benjii-dashboard", "compliance-dashboard", "customer-portal",
    "exchange-dashboard", "governance-dashboard", "ledger-dashboard", "one-dashboard",
    "sentinel-dashboard", "settlements-dashboard", "verification-portal"
)

# Services that use no prefix
$plainServices = @(
    "admin-portal", "aile-dashboard", "auth-dashboard", "command-dashboard",
    "crm-portal", "dex-dashboard", "ecostress-lab", "elite-bank",
    "escrow-webhook", "gbcc-dashboard", "irr-dashboard", "kip-dashboard",
    "lick-dashboard", "ncd-portal", "onboarding-portal", "overdraft-dashboard",
    "superadmin-dashboard", "swift-dashboard", "treasury-dashboard",
    "vault-dashboard"
)

$runIds = @{}

foreach ($svc in $korenetsvcPrefix) {
    $img = "korenet/${svc}:${tag}"
    Write-Host "[SUBMIT] $img"
    $out = az.cmd acr build --registry korenetsacr --image $img --file "services/$svc/Dockerfile" "services/$svc" --no-wait 2>&1
    $runId = ($out | Select-String "Queued a build with ID: (\w+)").Matches[0].Groups[1].Value
    if ($runId) { $runIds[$svc] = $runId; Write-Host "  RunID: $runId" }
}

foreach ($svc in $plainServices) {
    $img = "${svc}:${tag}"
    Write-Host "[SUBMIT] $img"
    $out = az.cmd acr build --registry korenetsacr --image $img --file "services/$svc/Dockerfile" "services/$svc" --no-wait 2>&1
    $runId = ($out | Select-String "Queued a build with ID: (\w+)").Matches[0].Groups[1].Value
    if ($runId) { $runIds[$svc] = $runId; Write-Host "  RunID: $runId" }
}

Write-Host "`n[BATCH] All $($runIds.Count) builds submitted for tag $tag"
$runIds.GetEnumerator() | Sort-Object Key | ForEach-Object { Write-Host "  $($_.Key) = $($_.Value)" }
$runIds.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" } | Out-File "_acr_batch_77711_runids.txt" -Encoding utf8
Write-Host "`nRun IDs saved to _acr_batch_77711_runids.txt"
