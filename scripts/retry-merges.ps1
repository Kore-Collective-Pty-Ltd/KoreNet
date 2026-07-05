# Retry merges for previously failed branches and write outputs into .git/
$branches = @(
  'origin/devin/1726646814-hsbc-hk-kip-packs',
  'origin/devin/1757513496-dissolve-hsbc-citibank-pairing',
  'origin/devin/1757514958-749m-usd-comprehensive-pdf-vault-release',
  'origin/devin/1757527005-hsbc-hk-3x-transfers',
  'origin/devin/1757756660-chase-company-ledger-settlement',
  'origin/devin/1757833503-fnb-dixon-withdrawal-20b',
  'origin/devin/1758182573-tls-wildcard-secrets-sweep',
  'origin/devin/1758220502-emirates-5m-usd-flash-settlement',
  'origin/devin/1758288988-50k-zar-bw-maiden-payment-execution',
  'origin/feature/enhanced-reports',
  'origin/feature/kip-report-pack-generator',
  'origin/release/7.7.7-20250920232421',
  'origin/remediation/annotate-verifyfalse-20250919'
)

foreach ($b in $branches) {
  $safeName = ($b -replace '[^a-zA-Z0-9_.-]','_')
  Write-Output "=== MERGE: $b (-> main) ==="
  $outFile = ".git/merge-output-$safeName.txt"
  $confFile = ".git/merge-conflicts-$safeName.txt"

  git merge --no-edit --no-ff $b 2>&1 | Tee-Object -FilePath $outFile
  if ($LASTEXITCODE -ne 0) {
    Write-Output "MERGE FAILED: $b"
    git diff --name-only --diff-filter=U | Tee-Object -FilePath $confFile
    git merge --abort 2>$null
  } else {
    Write-Output "MERGE OK: $b"
  }
}

Write-Output '--- Done. Listing outputs:'
Get-ChildItem -Path .git\merge-output* -File -ErrorAction SilentlyContinue | ForEach-Object { $_.Name }
Get-ChildItem -Path .git\merge-conflicts* -File -ErrorAction SilentlyContinue | ForEach-Object { $_.Name }
