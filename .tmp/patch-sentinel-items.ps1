$ErrorActionPreference = "Continue"
$deps = kubectl get deployments -n korenet --no-headers -o custom-columns="NAME:.metadata.name" 2>&1
$fixed = 0
$skipped = 0
$failed = 0
$idx = 0

foreach ($d in $deps) {
  $d = $d.Trim()
  if (-not $d) { continue }
  $idx++

  $volJson = kubectl get deployment $d -n korenet -o "jsonpath={.spec.template.spec.volumes}" 2>&1
  if ($volJson -notlike "*sentinel--*") { $skipped++; continue }

  # Parse volume index of sentinel-config
  $vols = kubectl get deployment $d -n korenet -o json 2>&1 | ConvertFrom-Json
  $volList = $vols.spec.template.spec.volumes
  $volIdx = -1
  for ($i = 0; $i -lt $volList.Count; $i++) {
    if ($volList[$i].name -eq "sentinel-config") { $volIdx = $i; break }
  }
  if ($volIdx -lt 0) { Write-Host "[$idx] $d SKIP (no sentinel-config volume found)"; $skipped++; continue }

  $patchJson = "[{`"op`":`"remove`",`"path`":`"/spec/template/spec/volumes/$volIdx/configMap/items`"}]"
  $patchFile = ".tmp\si-patch-$idx.json"
  $patchJson | Out-File -FilePath $patchFile -Encoding ascii -NoNewline
  $result = kubectl patch deployment $d -n korenet --type=json --patch-file $patchFile 2>&1
  if ($result -like "*patched*") {
    Write-Host "[$idx] $d FIXED (vol[$volIdx] items removed)"
    $fixed++
  } else {
    Write-Host "[$idx] $d FAILED: $result"
    $failed++
  }
}

Write-Host ""
Write-Host "Done. Fixed: $fixed  Skipped: $skipped  Failed: $failed"
