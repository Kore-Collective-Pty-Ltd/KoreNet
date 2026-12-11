$ErrorActionPreference = 'SilentlyContinue'
$cid = "RB-MSF-V1-mesh-heal-" + ([guid]::NewGuid().ToString())
Write-Output "CORRELATION_ID=$cid"

Write-Output ""
Write-Output "############ (A1) SAFE HEAL: delete flapping mcp-control-plane pod ############"
Write-Output "-- before --"
kubectl get pods -n korenet-copilot -l app=mcp-control-plane -o "custom-columns=POD:.metadata.name,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount" 2>&1
# Delete only the NOT-ready pod; the ready replica keeps the service up
$bad = kubectl get pods -n korenet-copilot -l app=mcp-control-plane -o json 2>$null | ConvertFrom-Json
foreach ($p in $bad.items) {
  $ready = $p.status.containerStatuses[0].ready
  if (-not $ready) {
    Write-Output ("Deleting NOT-ready pod: " + $p.metadata.name)
    kubectl delete pod $p.metadata.name -n korenet-copilot --grace-period=15 2>&1
  }
}

Write-Output ""
Write-Output "############ (A2) sentinel-forceclear crash logs (read-only) ############"
foreach ($comp in @('engine','service')) {
  $dep = "sentinel-forceclear-$comp"
  Write-Output "==== $dep ===="
  $pod = kubectl get pods -n sentinel -l "app.kubernetes.io/name=sentinel-forceclear,app.kubernetes.io/component=$comp" -o jsonpath='{.items[0].metadata.name}' 2>$null
  if (-not $pod) { $pod = kubectl get pods -n sentinel -o name 2>$null | Select-String $dep | Select-Object -First 1 }
  Write-Output "POD: $pod"
  Write-Output "-- current tail --"
  kubectl logs $pod -n sentinel --tail=20 2>&1
  Write-Output "-- previous crash tail --"
  kubectl logs $pod -n sentinel --previous --tail=20 2>&1
  Write-Output ""
}

Write-Output ""
Write-Output "############ (B) MCP backend env + SecretProviderClass inspection (read-only) ############"
foreach ($dep in @('mcp-fabric-proxy','mcp-postgres','mcp-foundry-toolkit')) {
  Write-Output "==================== $dep ===================="
  Write-Output "-- container env (name -> source) --"
  kubectl get deploy $dep -n korenet-copilot -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}{" -> "}{.value}{.valueFrom.secretKeyRef.name}{"#"}{.valueFrom.secretKeyRef.key}{.valueFrom.configMapKeyRef.name}{"\n"}{end}' 2>&1
  Write-Output "-- envFrom --"
  kubectl get deploy $dep -n korenet-copilot -o jsonpath='{range .spec.template.spec.containers[0].envFrom[*]}{.secretRef.name}{.configMapRef.name}{"\n"}{end}' 2>&1
  Write-Output "-- volumes (csi/secret) --"
  kubectl get deploy $dep -n korenet-copilot -o jsonpath='{range .spec.template.spec.volumes[*]}{.name}{" csi="}{.csi.driver}{" spc="}{.csi.volumeAttributes.secretProviderClass}{" secret="}{.secret.secretName}{"\n"}{end}' 2>&1
  Write-Output ""
}
Write-Output "-- SecretProviderClasses in korenet-copilot --"
kubectl get secretproviderclass -n korenet-copilot 2>&1
