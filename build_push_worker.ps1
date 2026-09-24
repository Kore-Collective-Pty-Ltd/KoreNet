param([string]$path)
$name = Split-Path $path -Leaf
$tag = "korenetsacr.azurecr.io/korenet/$name:7.7.7"
Write-Output "=== START $name ($tag) ==="
# put logs next to this script so Start-Job jobs write to a known location
$outDir = $PSScriptRoot
$buildLog = Join-Path $outDir ("build_" + $name + ".log")
$pushLog = Join-Path $outDir ("push_" + $name + ".log")
try {
  docker build -t $tag $path 2>&1 | Tee-Object -FilePath $buildLog
  docker push $tag 2>&1 | Tee-Object -FilePath $pushLog
  Write-Output "=== DONE $name ==="
} catch {
  $err = $_.ToString()
  Write-Output ("=== FAIL " + $name + ": " + $err + " ===")
}
