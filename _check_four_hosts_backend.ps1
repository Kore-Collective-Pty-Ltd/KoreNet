$ErrorActionPreference = 'Continue'

function Get-ArgoTracking($kind, $ns, $name) {
  $v = kubectl --context akskoreneet get $kind $name -n $ns -o "jsonpath={.metadata.annotations.argocd\.argoproj\.io/tracking-id}" 2>$null
  if ([string]::IsNullOrWhiteSpace($v)) { return "(untracked)" }
  return $v
}

Write-Output "=== ArgoCD tracking ==="
Write-Output "korenet-akskoreneet-controlcenter (ingress): $(Get-ArgoTracking 'ingress' 'korenet' 'korenet-akskoreneet-controlcenter')"
Write-Output "controlcenter (ingress):                     $(Get-ArgoTracking 'ingress' 'korenet' 'controlcenter')"
Write-Output "korenet-akskoreneet-controlcenter-frontend (svc): $(Get-ArgoTracking 'service' 'korenet' 'korenet-akskoreneet-controlcenter-frontend')"
Write-Output "controlcenter-frontend (svc):                 $(Get-ArgoTracking 'service' 'korenet' 'controlcenter-frontend')"
Write-Output "korenet-admin-portal (ingress):                $(Get-ArgoTracking 'ingress' 'default' 'korenet-admin-portal')"
Write-Output "korenet-kcm1 (ingress):                        $(Get-ArgoTracking 'ingress' 'default' 'korenet-kcm1')"

Write-Output ""
Write-Output "=== Deployments behind each service ==="
foreach ($pair in @(
    @{ns='korenet'; svc='korenet-akskoreneet-controlcenter-frontend'},
    @{ns='korenet'; svc='controlcenter-frontend'},
    @{ns='default'; svc='korenet-admin-portal'},
    @{ns='default'; svc='kcm1-frontend'}
  )) {
  $selJson = kubectl --context akskoreneet get service $pair.svc -n $pair.ns -o json 2>$null | ConvertFrom-Json
  if (-not $selJson) { Write-Output "$($pair.ns)/$($pair.svc): SERVICE NOT FOUND"; continue }
  $sel = $selJson.spec.selector
  $selStr = ($sel.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ','
  $pods = kubectl --context akskoreneet get pods -n $pair.ns -l $selStr -o json 2>$null | ConvertFrom-Json
  $podCount = if ($pods) { $pods.items.Count } else { 0 }
  $img = if ($podCount -gt 0) { $pods.items[0].spec.containers[0].image } else { "(no pods)" }
  Write-Output "$($pair.ns)/$($pair.svc) selector=[$selStr] pods=$podCount image=$img"
}
