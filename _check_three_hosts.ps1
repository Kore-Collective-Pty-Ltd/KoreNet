$hosts = @('approvals.korenet.cloud','controlcenter.korenet.cloud','kcm1.korenet.cloud')
$all = kubectl --context akskoreneet get ingress -A -o json | ConvertFrom-Json
$rows = foreach ($h in $hosts) {
  foreach ($item in $all.items) {
    foreach ($rule in $item.spec.rules) {
      if ($rule.host -eq $h) {
        [pscustomobject]@{
          Host      = $h
          Namespace = $item.metadata.namespace
          Ingress   = $item.metadata.name
          Created   = $item.metadata.creationTimestamp
          Service   = $rule.http.paths[0].backend.service.name
          Port      = $rule.http.paths[0].backend.service.port.number
        }
      }
    }
  }
}
$rows | Sort-Object Host, Created | ConvertTo-Json -Depth 3 | Out-File "$env:TEMP\three_hosts_ingress.json" -Encoding utf8
Get-Content "$env:TEMP\three_hosts_ingress.json"
