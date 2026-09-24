$ErrorActionPreference = 'SilentlyContinue'

Write-Output "==== Does 'korenet-secrets' exist where forceclear references it? ===="
foreach ($ns in @('sentinel','default','korenetprod','korenet')) {
  $has = kubectl get secret korenet-secrets -n $ns -o name 2>$null
  Write-Output ("  ns={0,-14} korenet-secrets: {1}" -f $ns, ($(if($has){'EXISTS'}else{'MISSING'})))
}

Write-Output ""
Write-Output "==== Keys inside sentinel ns forceclear envFrom secret (NAMES ONLY) ===="
kubectl get secret korenet-akskoreneet-sentinel-forceclear-secrets -n sentinel -o jsonpath='{range $k,$v := .data}{$k}{"\n"}{end}' 2>&1

Write-Output ""
Write-Output "==== If korenet-secrets exists in sentinel, its keys (NAMES ONLY) ===="
kubectl get secret korenet-secrets -n sentinel -o jsonpath='{range $k,$v := .data}{$k}{"\n"}{end}' 2>&1

Write-Output ""
Write-Output "==== How do HEALTHY sentinel Cosmos consumers wire Cosmos? (default ns) ===="
foreach ($dep in @('sentinel-ledger-finality','sentinel-inbound-worker','sentinel')) {
  Write-Output "-- $dep --"
  kubectl get deploy $dep -n default -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}{" <- secret="}{.valueFrom.secretKeyRef.name}{"#"}{.valueFrom.secretKeyRef.key}{"\n"}{end}' 2>&1 | Select-String -Pattern 'Cosmos|cosmos'
  kubectl get deploy $dep -n default -o jsonpath='{range .spec.template.spec.containers[0].envFrom[*]}{"envFrom secret="}{.secretRef.name}{"\n"}{end}' 2>&1
}

Write-Output ""
Write-Output "==== Compare: is forceclear-secrets' Cosmos value the SAME object as the healthy ones? ===="
Write-Output "(We compare which SECRET each path resolves Cosmos from; values never printed.)"
