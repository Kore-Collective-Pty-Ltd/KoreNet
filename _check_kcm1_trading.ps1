Write-Output "=== kcm1-frontend content fingerprint (isolated) ==="
kubectl --context akskoreneet run probe-kcm1-b --image=curlimages/curl:8.10.1 --restart=Never -n default --rm -i --quiet --command -- sh -c "echo ROOT:; curl -s http://kcm1-frontend.default.svc.cluster.local/ | head -c 500; echo; echo BOGUS:; curl -s -o /dev/null -w 'code=%{http_code} size=%{size_download}\n' http://kcm1-frontend.default.svc.cluster.local/totally-made-up-route-xyz"

Write-Output ""
Write-Output "=== trading.korenet.cloud ingress lookup (case-insensitive + all hosts dump) ==="
$all = kubectl --context akskoreneet get ingress -A -o json | ConvertFrom-Json
$found = $false
foreach ($item in $all.items) {
  foreach ($rule in $item.spec.rules) {
    if ($rule.host -and $rule.host.ToLower().Contains('trading')) {
      $found = $true
      [pscustomobject]@{ Namespace = $item.metadata.namespace; Ingress = $item.metadata.name; Created = $item.metadata.creationTimestamp; Host = $rule.host; Service = $rule.http.paths[0].backend.service.name; Port = $rule.http.paths[0].backend.service.port.number }
    }
  }
}
if (-not $found) { Write-Output "NO ingress rule contains 'trading' anywhere in the cluster" }
