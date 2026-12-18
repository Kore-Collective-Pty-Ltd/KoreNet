Write-Output "=== korenet-admin-portal service selector + pods (approvals target) ==="
kubectl --context akskoreneet get pods -n default -l 'app.kubernetes.io/instance=korenet,app.kubernetes.io/name=admin-portal' -o custom-columns=NAME:.metadata.name,IMAGE:.spec.containers[0].image,START:.status.startTime,READY:.status.containerStatuses[0].ready

Write-Output ""
Write-Output "=== all deployments with 'admin-portal' in the name (any namespace) ==="
kubectl --context akskoreneet get deployments -A -o json | ConvertFrom-Json | ForEach-Object {
  $_.items | Where-Object { $_.metadata.name -match 'admin-portal' } | ForEach-Object {
    [pscustomobject]@{
      Namespace = $_.metadata.namespace
      Name      = $_.metadata.name
      Image     = $_.spec.template.spec.containers[0].image
      Ready     = "$($_.status.readyReplicas)/$($_.spec.replicas)"
    }
  }
} | Format-Table -AutoSize

Write-Output ""
Write-Output "=== services matching 'admin-portal' (any namespace) ==="
kubectl --context akskoreneet get services -A -o json | ConvertFrom-Json | ForEach-Object {
  $_.items | Where-Object { $_.metadata.name -match 'admin-portal' } | ForEach-Object {
    $selStr = ($_.spec.selector.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ','
    [pscustomobject]@{ Namespace = $_.metadata.namespace; Name = $_.metadata.name; Selector = $selStr }
  }
} | Format-Table -AutoSize
