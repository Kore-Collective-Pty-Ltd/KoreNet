$env:PATH="$env:USERPROFILE\.azure-kubelogin;$env:PATH"
Set-Location C:\Code\korenetnew
$tag = "20260704-lax"
$portals = @(
  'admin-portal','aile-dashboard','auth-dashboard','banking-portal','benjii-dashboard',
  'command-dashboard','compliance-dashboard','crm-portal','customer-portal','dex-dashboard',
  'exchange-dashboard','gbcc-dashboard','governance-dashboard','irr-dashboard','kip-dashboard',
  'ledger-dashboard','lick-dashboard','onboarding-portal','one-dashboard','overdraft-dashboard',
  'sentinel-dashboard','settlements-dashboard','superadmin-dashboard','swift-dashboard',
  'treasury-dashboard','vault-dashboard','verification-portal'
)
$done = @{}
$deadline = (Get-Date).AddMinutes(40)
Write-Host "=== Rolling out $tag as images become available ==="
while ($done.Count -lt $portals.Count -and (Get-Date) -lt $deadline) {
  foreach ($p in $portals) {
    if ($done.ContainsKey($p)) { continue }
    $tags = @(az acr repository show-tags --name korenetsacr --repository $p -o tsv 2>$null)
    if ($tags -contains $tag) {
      kubectl set image "deployment/$p" "$p=korenetsacr.azurecr.io/${p}:$tag" -n default 2>$null | Out-Null
      # Also set the env so intent is explicit even though code default is Lax.
      kubectl set env "deployment/$p" AUTH_SESSION_COOKIE_SAMESITE=Lax -n default 2>$null | Out-Null
      Write-Host "ROLLED $p"
      $done[$p] = $true
    }
  }
  if ($done.Count -lt $portals.Count) { Start-Sleep 25 }
}
Write-Host "=== rolled $($done.Count)/$($portals.Count) ==="
$portals | Where-Object { -not $done.ContainsKey($_) } | ForEach-Object { "PENDING $_" }
