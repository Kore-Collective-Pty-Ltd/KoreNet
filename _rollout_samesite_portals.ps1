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

$done = @{}
$deadline = (Get-Date).AddMinutes(30)
Write-Host "=== Waiting for tags + rolling out (tag $tag) ==="
while ($done.Count -lt $portals.Count -and (Get-Date) -lt $deadline) {
  foreach ($p in $portals) {
    if ($done.ContainsKey($p)) { continue }
    $tags = az acr repository show-tags --name korenetsacr --repository $p -o tsv 2>$null
    if ($tags -match [regex]::Escape($tag)) {
      $img = "korenetsacr.azurecr.io/${p}:$tag"
      # container name equals deployment name for these portals
      kubectl set image "deployment/$p" "$p=$img" -n default 2>$null | Out-Null
      Write-Host "ROLLED $p -> $img (exit=$LASTEXITCODE)"
      $done[$p] = $true
    }
  }
  if ($done.Count -lt $portals.Count) { Start-Sleep 20 }
}
Write-Host "=== Rolled out $($done.Count)/$($portals.Count) ==="
$portals | Where-Object { -not $done.ContainsKey($_) } | ForEach-Object { "PENDING $_" }
