$ErrorActionPreference = 'SilentlyContinue'

Write-Output "############ control-plane heal verification ############"
kubectl get pods -n korenet-copilot -l app=mcp-control-plane -o "custom-columns=POD:.metadata.name,PHASE:.status.phase,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount,AGE:.metadata.creationTimestamp" 2>&1

Write-Output ""
Write-Output "############ sentinel-forceclear env (find Cosmos conn-string source) ############"
foreach ($comp in @('engine','service')) {
  $dep = "sentinel-forceclear-$comp"
  Write-Output "==== $dep ===="
  kubectl get deploy $dep -n sentinel -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}{" -> value=\""}{.value}{"\" secret="}{.valueFrom.secretKeyRef.name}{"#"}{.valueFrom.secretKeyRef.key}{" cfg="}{.valueFrom.configMapKeyRef.name}{"#"}{.valueFrom.configMapKeyRef.key}{"\n"}{end}' 2>&1
  Write-Output "-- envFrom --"
  kubectl get deploy $dep -n sentinel -o jsonpath='{range .spec.template.spec.containers[0].envFrom[*]}{"secret="}{.secretRef.name}{" cfg="}{.configMapRef.name}{"\n"}{end}' 2>&1
  Write-Output ""
}

Write-Output "############ secrets present in sentinel ns (names only) ############"
kubectl get secrets -n sentinel 2>&1 | Select-String -Pattern 'cosmos|sentinel|forceclear|conn|db'

Write-Output ""
Write-Output "############ mcp-common-config keys (non-secret configmap) ############"
kubectl get configmap mcp-common-config -n korenet-copilot -o jsonpath='{range $k,$v := .data}{$k}{" = "}{$v}{"\n"}{end}' 2>&1

Write-Output ""
Write-Output "############ secrets present in korenet-copilot (names only) ############"
kubectl get secrets -n korenet-copilot 2>&1 | Select-String -Pattern 'pg|postgres|fabric|foundry|cosmos|conn|pnr|sentinel'
