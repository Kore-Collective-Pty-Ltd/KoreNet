$az = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
$portals = @(
  'admin-portal','aile-dashboard','auth-dashboard','bank-dashboard','banking-portal',
  'benjii-dashboard','command-dashboard','compliance-dashboard','crm-portal','customer-portal',
  'dex-dashboard','exchange-dashboard','gbcc-dashboard','governance-dashboard','irr-dashboard',
  'kip-dashboard','ledger-dashboard','lick-dashboard','ncd-portal','onboarding-portal',
  'one-dashboard','overdraft-dashboard','sentinel-dashboard','settlements-dashboard',
  'superadmin-dashboard','swift-dashboard','treasury-dashboard','vault-dashboard','verification-portal'
)
$missing = @()
foreach ($p in $portals) {
    $tags = (& $az acr repository show-tags --name korenetsacr --repository $p 2>&1) -join ","
    if ($tags -match '77\.7\.38') {
        Write-Output "OK:      $p"
    } else {
        $missing += $p
        Write-Output "MISSING: $p"
    }
}
Write-Output ""
Write-Output "Summary: $($portals.Count - $missing.Count)/29 ready"
Write-Output "Missing: $($missing -join ', ')"
