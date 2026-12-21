$ErrorActionPreference = 'SilentlyContinue'
$ns = 'default'; $svc = 'korenet-comms-pnr'

Write-Output "== service selector + ports =="
kubectl get svc $svc -n $ns -o jsonpath='selector={.spec.selector}{"\n"}ports={range .spec.ports[*]}{.port}->{.targetPort} {end}{"\n"}' 2>&1
$sel = (kubectl get svc $svc -n $ns -o jsonpath='{.spec.selector.app}')
Write-Output "selectorApp=$sel"

Write-Output ""
Write-Output "== endpoints (are pods wired?) =="
kubectl get endpoints $svc -n $ns -o jsonpath='{range .subsets[*].addresses[*]}{.ip}{" "}{end}{"\n"}' 2>&1

Write-Output ""
Write-Output "== pods behind selector =="
kubectl get pods -n $ns -l "app=$sel" -o "custom-columns=POD:.metadata.name,READY:.status.containerStatuses[0].ready,PHASE:.status.phase,RESTARTS:.status.containerStatuses[0].restartCount,REASON:.status.containerStatuses[0].state.waiting.reason,EXIT:.status.containerStatuses[0].lastState.terminated.reason,IMAGE:.spec.containers[0].image" 2>&1

$pod = (kubectl get pods -n $ns -l "app=$sel" -o jsonpath='{.items[0].metadata.name}' 2>$null)
Write-Output ""
Write-Output "== POD=$pod  probe + ports + env (routing) =="
kubectl get pod $pod -n $ns -o jsonpath='readiness={.spec.containers[0].readinessProbe.httpGet.path}:{.spec.containers[0].readinessProbe.httpGet.port}{"\n"}liveness={.spec.containers[0].livenessProbe.httpGet.path}:{.spec.containers[0].livenessProbe.httpGet.port}{"\n"}ports={range .spec.containers[0].ports[*]}{.name}:{.containerPort} {end}{"\n"}' 2>&1
kubectl get pod $pod -n $ns -o jsonpath='{range .spec.containers[0].env[*]}{.name}{" = "}{.value}{.valueFrom.secretKeyRef.name}{.valueFrom.configMapKeyRef.name}{"\n"}{end}' 2>&1 | Select-String -Pattern 'PNR|UPSTREAM|TARGET|koreops|BACKEND|PROXY|URL|PORT|HOST'

Write-Output ""
Write-Output "== current log tail =="
kubectl logs $pod -n $ns --tail=20 2>&1
Write-Output "== previous crash tail =="
kubectl logs $pod -n $ns --previous --tail=15 2>&1

Write-Output ""
Write-Output "== recent pod events =="
kubectl get events -n $ns --field-selector involvedObject.name=$pod 2>&1 | Select-Object -Last 8
