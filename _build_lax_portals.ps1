$env:PATH="$env:USERPROFILE\.azure-kubelogin;$env:PATH"
Set-Location C:\Code\korenetnew
$tag = "20260704-lax"
# All portals except crm-portal build from their own service dir.
$svcDir = @(
  'admin-portal','aile-dashboard','auth-dashboard','banking-portal','benjii-dashboard',
  'command-dashboard','compliance-dashboard','customer-portal','dex-dashboard',
  'exchange-dashboard','gbcc-dashboard','governance-dashboard','irr-dashboard','kip-dashboard',
  'ledger-dashboard','lick-dashboard','onboarding-portal','one-dashboard','overdraft-dashboard',
  'sentinel-dashboard','settlements-dashboard','superadmin-dashboard','swift-dashboard',
  'treasury-dashboard','vault-dashboard','verification-portal'
)
Write-Host "=== Queueing $($svcDir.Count) service-dir builds + crm-portal (tag $tag) ==="
foreach ($p in $svcDir) {
  az acr build --registry korenetsacr --image "${p}:$tag" --file "services/$p/Dockerfile" "services/$p" --no-logs -o none 2>$null
  Write-Host "queued $p (exit=$LASTEXITCODE)"
}
# crm-portal: Dockerfile.acr copies crm-portal/ + shared/ -> context = services/
az acr build --registry korenetsacr --image "crm-portal:$tag" --file "services/crm-portal/Dockerfile.acr" "services" --no-logs -o none 2>$null
Write-Host "queued crm-portal (exit=$LASTEXITCODE)"
Write-Host "=== all 27 queued ==="
