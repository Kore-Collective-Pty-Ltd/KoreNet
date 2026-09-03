Write-Output "=== default/admin-portal deployment ==="
kubectl --context akskoreneet get deployment admin-portal -n default -o json | ConvertFrom-Json | ForEach-Object {
  [pscustomobject]@{
    Image = $_.spec.template.spec.containers[0].image
    Ready = "$($_.status.readyReplicas)/$($_.spec.replicas)"
    Managed = $_.metadata.annotations.'argocd.argoproj.io/tracking-id'
  }
}

Write-Output ""
Write-Output "=== kcm1-frontend content fingerprint (in-cluster) ==="
kubectl --context akskoreneet run probe-kcm1 --image=curlimages/curl:8.10.1 --restart=Never -n default --rm -i --quiet --command -- sh -c "curl -s -o /dev/null -w 'root=%{http_code} size=%{size_download}\n' http://kcm1-frontend.default.svc.cluster.local/; curl -s -o /dev/null -w 'bogus=%{http_code} size=%{size_download}\n' http://kcm1-frontend.default.svc.cluster.local/totally-made-up-route-xyz"

Write-Output ""
Write-Output "=== controlcenter-frontend content fingerprint (in-cluster) + bogus path ==="
kubectl --context akskoreneet run probe-cc --image=curlimages/curl:8.10.1 --restart=Never -n korenet --rm -i --quiet --command -- sh -c "curl -s http://controlcenter-frontend.korenet.svc.cluster.local/ | head -c 400; echo; curl -s -o /dev/null -w 'bogus=%{http_code}\n' http://controlcenter-frontend.korenet.svc.cluster.local/totally-made-up-route-xyz"

Write-Output ""
Write-Output "=== trading.korenet.cloud ingress + backend ==="
$all = kubectl --context akskoreneet get ingress -A -o json | ConvertFrom-Json
foreach ($item in $all.items) {
  foreach ($rule in $item.spec.rules) {
    if ($rule.host -eq 'trading.korenet.cloud') {
      [pscustomobject]@{ Namespace = $item.metadata.namespace; Ingress = $item.metadata.name; Created = $item.metadata.creationTimestamp; Service = $rule.http.paths[0].backend.service.name; Port = $rule.http.paths[0].backend.service.port.number }
    }
  }
}
