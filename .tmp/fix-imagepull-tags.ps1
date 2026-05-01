$acr = "korenetsacr.azurecr.io"
$ns = "korenet"

$fixes = @(
  # [deployment, container-name, new-image]
  @("korenet-akskoreneet-accounts-orchestrator",       "accounts-orchestrator",        "$acr/accounts-orchestrator:7.7.7"),
  @("korenet-akskoreneet-atomic-settlement-service",   "atomic-settlement-service",    "$acr/atomic-settlement-service:7.7.7-atomic-fix-20260426211333"),
  @("korenet-akskoreneet-benjii-frontend",             "benjii-frontend",              "$acr/korenet/benjii-frontend:77.7.7"),
  @("korenet-akskoreneet-forensic-pack",               "forensic-pack",                "$acr/forensic-pack:77.7.7"),
  @("korenet-akskoreneet-sa-payment-visibility",       "sa-payment-visibility",        "$acr/korenet/sa-payment-visibility:77.7.7"),
  @("korenet-akskoreneet-sentinel-enforce",            "sentinel-enforce",             "$acr/sentinel-enforce:77.7.7"),
  @("korenet-akskoreneet-sentinel-forceclear-engine",  "sentinel-forceclear-engine",   "$acr/korenet/sentinel-forceclear-engine:77.7.7"),
  @("korenet-akskoreneet-sentinel-forceclear-service", "sentinel-forceclear-service",  "$acr/korenet/sentinel-forceclear-service:77.7.7"),
  @("korenet-akskoreneet-sentinel-persona",            "sentinel-persona",             "$acr/korenet/sentinel-persona:77.7.7")
)

foreach ($fix in $fixes) {
  $deploy  = $fix[0]
  $cname   = $fix[1]
  $image   = $fix[2]
  Write-Host "Patching $deploy -> $image"
  kubectl set image deployment/$deploy "${cname}=${image}" -n $ns 2>&1 | Write-Host
}

Write-Host "Done."
