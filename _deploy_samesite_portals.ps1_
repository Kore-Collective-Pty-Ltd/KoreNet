$env:PATH="$env:USERPROFILE\.azure-kubelogin;$env:PATH"
Set-Location C:\Code\korenetnew
$tag = "20260703-samesite"
$portals = @(
  'admin-portal','aile-dashboard','auth-dashboard','banking-portal','benjii-dashboard',
  'command-dashboard','compliance-dashboard','crm-portal','customer-portal','dex-dashboard',
  'exchange-dashboard','gbcc-dashboard','governance-dashboard','irr-dashboard','kip-dashboard',
  'ledger-dashboard','lick-dashboard','onboarding-portal','one-dashboard','overdraft-dashboard',
  'sentinel-dashboard','settlements-dashboard','superadmin-dashboard','swift-dashboard',
  'treasury-dashboard','vault-dashboard','verification-portal'
)

Write-Host "=== Queueing $($portals.Count) ACR builds (tag $tag) ==="
foreach ($p in $portals) {
  $ctx = "services/$p"
  if (-not (Test-Path "$ctx/Dockerfile")) { Write-Host "SKIP $p (no Dockerfile)"; continue }
  az acr build --registry korenetsacr --image "${p}:$tag" --file "$ctx/Dockerfile" $ctx --no-logs -o none 2>$null
  Write-Host "queued $p (exit=$LASTEXITCODE)"
}
Write-Host "=== All builds queued ==="
