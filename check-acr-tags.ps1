$images = @(
  @{ repo="api"; tag="77.7.11" },
  @{ repo="apikoremesh"; tag="77.7.11" },
  @{ repo="atomic-settlement"; tag="7.7.7" },
  @{ repo="atomic-settlement"; tag="77.7.7" },
  @{ repo="blockchainmonitor"; tag="77.7.11" },
  @{ repo="bonds"; tag="77.7.11" },
  @{ repo="cardtokenvault"; tag="77.7.11" },
  @{ repo="celestial-quantum-orchestrator"; tag="77.7.11" },
  @{ repo="certifications"; tag="77.7.11" },
  @{ repo="escrow"; tag="77.7.11" },
  @{ repo="frontliners"; tag="77.7.11" },
  @{ repo="fx"; tag="77.7.11" },
  @{ repo="gbcc-transactionflow"; tag="77.7.11" },
  @{ repo="globalpassport"; tag="77.7.11" },
  @{ repo="hummingbird"; tag="77.7.11" },
  @{ repo="itt-dashboard"; tag="77.7.11" },
  @{ repo="kcsa"; tag="77.7.11" },
  @{ repo="keymanagement"; tag="77.7.11" },
  @{ repo="kore-reconcile"; tag="77.7.11" },
  @{ repo="koreai-integration"; tag="77.7.11" },
  @{ repo="korechain-api"; tag="77.7.11" },
  @{ repo="korechain-listener"; tag="77.7.11" },
  @{ repo="koredex"; tag="77.7.11" },
  @{ repo="koredoctor"; tag="77.7.11" },
  @{ repo="koreexchange"; tag="77.7.11" },
  @{ repo="koremesh"; tag="77.7.11" },
  @{ repo="korenet/compliance-dashboard"; tag="77.7.11" },
  @{ repo="korenet/controlcenter-frontend"; tag="77.7.11" },
  @{ repo="korenet/dex-dashboard"; tag="77.7.11" },
  @{ repo="korenet/emirates-islamic-bank-module"; tag="77.7.11" },
  @{ repo="korenet/gbcc"; tag="77.7.11" },
  @{ repo="korenet/ledger-dashboard"; tag="77.7.11" },
  @{ repo="korenet/settlements-dashboard"; tag="77.7.11" },
  @{ repo="korenet/topology"; tag="77.7.11" },
  @{ repo="korenet/transaction-gate"; tag="77.7.11" },
  @{ repo="koreoracle"; tag="77.7.11" },
  @{ repo="korepulse"; tag="77.7.11" },
  @{ repo="korerouter"; tag="77.7.11" },
  @{ repo="koresettlement"; tag="77.7.11" },
  @{ repo="koretunnel"; tag="77.7.11" },
  @{ repo="korevalues"; tag="77.7.11" },
  @{ repo="korevaultdao"; tag="77.7.11" },
  @{ repo="ledger-monitor"; tag="77.7.8" },
  @{ repo="lick-autofix"; tag="77.7.8" },
  @{ repo="lick"; tag="77.7.11" },
  @{ repo="lickcli"; tag="77.7.11" },
  @{ repo="nvidiaaifoundry-integration"; tag="77.7.11" },
  @{ repo="onboarding-portal"; tag="77.7.11" },
  @{ repo="one-korenet"; tag="77.7.11" },
  @{ repo="onofframp"; tag="77.7.11" },
  @{ repo="payblockx"; tag="77.7.11" },
  @{ repo="paymentreconciliation"; tag="77.7.11" },
  @{ repo="payments"; tag="77.7.11" },
  @{ repo="prometheus"; tag="77.7.7" },
  @{ repo="quantum-handshake"; tag="77.7.11" },
  @{ repo="rails-provisioning"; tag="77.7.11" },
  @{ repo="razorpay"; tag="77.7.7" },
  @{ repo="revolut"; tag="77.7.11" },
  @{ repo="sahara"; tag="77.7.11" },
  @{ repo="satellite-feed"; tag="77.7.11" },
  @{ repo="sniffsniff"; tag="77.7.11" },
  @{ repo="sovereignbridge"; tag="77.7.11" },
  @{ repo="stablecoin"; tag="77.7.11" },
  @{ repo="stripe-webhook-injector"; tag="77.7.8" },
  @{ repo="tenant-identity"; tag="77.7.11" },
  @{ repo="tokenization"; tag="77.7.11" },
  @{ repo="ucc"; tag="77.7.11" },
  @{ repo="ull"; tag="77.7.11" },
  @{ repo="vip-portal-frontend"; tag="77.7.11" },
  @{ repo="wise"; tag="77.7.11" }
)

$results = @()
foreach ($img in $images) {
  $allTags = az acr repository show-tags --name korenetsacr --repository $img.repo --orderby time_desc -o tsv 2>&1
  if ($LASTEXITCODE -ne 0 -or ($allTags -join "") -match "not found|ERROR") {
    $status = "REPO_MISSING"
    $existingTags = "N/A"
  } elseif ($allTags -contains $img.tag) {
    $status = "OK"
    $existingTags = ($allTags | Select-Object -First 5) -join ", "
  } else {
    $status = "TAG_MISSING"
    $existingTags = ($allTags | Select-Object -First 5) -join ", "
  }
  $results += [PSCustomObject]@{
    Repo = $img.repo
    RequiredTag = $img.tag
    Status = $status
    ExistingTags = $existingTags
  }
  Write-Host "[$status] $($img.repo):$($img.tag)  existing=[$existingTags]"
}

Write-Host ""
Write-Host "=== SUMMARY ==="
$missing = $results | Where-Object { $_.Status -ne "OK" }
Write-Host "Total images checked: $($results.Count)"
Write-Host "OK: $(($results | Where-Object { $_.Status -eq 'OK' }).Count)"
Write-Host "TAG_MISSING (repo exists, tag not present): $(($results | Where-Object { $_.Status -eq 'TAG_MISSING' }).Count)"
Write-Host "REPO_MISSING (repo doesn't exist in ACR): $(($results | Where-Object { $_.Status -eq 'REPO_MISSING' }).Count)"
Write-Host ""
Write-Host "=== IMAGES THAT NEED TO BE PUSHED ==="
$missing | Format-Table Repo, RequiredTag, Status, ExistingTags -AutoSize
