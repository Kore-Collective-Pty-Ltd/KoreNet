$env:PATH="$env:USERPROFILE\.azure-kubelogin;$env:PATH"
Set-Location C:\Code\korenetnew
$env:PYTHONUTF8 = "1"
$tag = "20260704-bearerfix"
# All portals EXCEPT bank-dashboard (already live) and crm-portal (built separately, services/ context)
$portals = @(
  'admin-portal','aile-dashboard','auth-dashboard','banking-portal','benjii-dashboard',
  'command-dashboard','compliance-dashboard','customer-portal','dex-dashboard',
  'exchange-dashboard','gbcc-dashboard','governance-dashboard','irr-dashboard','kip-dashboard',
  'ledger-dashboard','lick-dashboard','onboarding-portal','one-dashboard','overdraft-dashboard',
  'sentinel-dashboard','settlements-dashboard','superadmin-dashboard','swift-dashboard',
  'treasury-dashboard','vault-dashboard','verification-portal'
)
Write-Host "=== Queueing $($portals.Count) ACR builds (tag $tag) ==="
foreach ($p in $portals) {
  az acr build --registry korenetsacr --image "${p}:$tag" --file "services/$p/Dockerfile" "services/$p" --no-logs -o none 2>$null
  Write-Host "queued $p (exit=$LASTEXITCODE)"
}
Write-Host "=== All builds queued ==="
