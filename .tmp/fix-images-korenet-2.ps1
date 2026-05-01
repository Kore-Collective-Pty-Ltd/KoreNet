$ns = "korenet"
$livefix2 = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"

$deployments = @(
  "korenet-akskoreneet-atomic-settlement-service",
  "korenet-akskoreneet-benjii-frontend",
  "korenet-akskoreneet-jpm-genesis",
  "korenet-akskoreneet-koreguard",
  "korenet-akskoreneet-koreoracle",
  "korenet-akskoreneet-sentinel-enforce",
  "korenet-akskoreneet-sentinel-forceclear-engine",
  "korenet-akskoreneet-sentinel-forceclear-service",
  "korenet-akskoreneet-sentinel-persona",
  "korenet-akskoreneet-togglemanagement",
  "korenet-akskoreneet-sa-payment-visibility"
)

$fixed = 0
$failed = 0

foreach ($d in $deployments) {
  $cname = kubectl get deployment $d -n $ns -o jsonpath="{.spec.template.spec.containers[0].name}" 2>&1
  if ($LASTEXITCODE -ne 0) {
    Write-Host "SKIP (not found): $d"
    continue
  }
  $result = kubectl set image deployment/$d "$cname=$livefix2" -n $ns 2>&1
  if ($LASTEXITCODE -eq 0) {
    Write-Host "FIXED: $d (container: $cname)"
    $fixed++
  } else {
    Write-Host "FAILED: $d -> $result"
    $failed++
  }
}

Write-Host ""
Write-Host "=== Done === Fixed: $fixed | Failed: $failed"
