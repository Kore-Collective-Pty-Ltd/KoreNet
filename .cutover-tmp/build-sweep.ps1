$failed = @(); $ok = 0
Get-Content .cutover-tmp/projects.txt | ForEach-Object {
  $p = $_.Trim(); if (-not $p) { return }
  $out = dotnet build $p --nologo -v q 2>&1 | Out-String
  if ($LASTEXITCODE -eq 0) { $ok++ } else {
    $failed += $p
    Add-Content .cutover-tmp/build-failures.log "=== $p ===`n$out"
  }
}
Write-Output "OK=$ok FAILED=$($failed.Count)"
$failed | ForEach-Object { Write-Output "FAIL: $_" }
