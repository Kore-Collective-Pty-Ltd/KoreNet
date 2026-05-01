$ErrorActionPreference = "Continue"

# Get all deployments in one call
Write-Host "Fetching all korenet deployments..."
$allDeps = kubectl get deployments -n korenet -o json 2>&1 | Out-String
$depList = $allDeps | ConvertFrom-Json

$fixed = 0; $skipped = 0; $failed = 0; $idx = 0

foreach ($dep in $depList.items) {
  $idx++
  $name = $dep.metadata.name
  $vols = $dep.spec.template.spec.volumes

  # Find sentinel-config volume index that has items with sentinel--
  $volIdx = -1
  for ($i = 0; $i -lt $vols.Count; $i++) {
    $v = $vols[$i]
    if ($v.name -eq "sentinel-config" -and $v.configMap.items -and
        ($v.configMap.items | Where-Object { $_.key -like "sentinel--*" })) {
      $volIdx = $i; break
    }
  }

  if ($volIdx -lt 0) { $skipped++; continue }

  $patchJson = "[{`"op`":`"remove`",`"path`":`"/spec/template/spec/volumes/$volIdx/configMap/items`"}]"
  $patchFile = ".tmp\si-$idx.json"
  $patchJson | Out-File -FilePath $patchFile -Encoding ascii -NoNewline
  $result = kubectl patch deployment $name -n korenet --type=json --patch-file $patchFile 2>&1
  Remove-Item $patchFile -ErrorAction SilentlyContinue

  if ($result -like "*patched*") {
    Write-Host "[$idx] $name FIXED (vol[$volIdx])"
    $fixed++
  } else {
    Write-Host "[$idx] $name FAILED: $result"
    $failed++
  }
}

Write-Host ""
Write-Host "Done. Fixed: $fixed  Skipped: $skipped  Failed: $failed"
