$ErrorActionPreference = 'SilentlyContinue'

Write-Output "######## registry URLs for the two blocking planes ########"
python -c "import json; d=json.load(open('KoreNet.API/Fleet/fleet-sovereign-control-planes.json')); [print(p['id'],'->',p['url']) for p in d['controlPlanes'] if p['id'] in ('kors-pnr','mcp-runbook')]"

Write-Output ""
Write-Output "######## PNR (pnr.korenet.cloud) ########"
Write-Output "-- pods (any ns) matching pnr --"
kubectl get pods -A 2>$null | Select-String -Pattern 'pnr'
Write-Output "-- ingress for host pnr.korenet.cloud --"
kubectl get ingress -A -o json 2>$null | python -c "import sys,json; d=json.load(sys.stdin); [print(i['metadata']['namespace'],i['metadata']['name'],'->',[ (r.get('host'), [ (p['path'], p['backend'].get('service',{}).get('name'), p['backend'].get('service',{}).get('port')) for p in r.get('http',{}).get('paths',[])]) for r in i['spec'].get('rules',[]) if 'pnr' in str(r.get('host',''))]) for i in d['items'] if any('pnr' in str(r.get('host','')) for r in i['spec'].get('rules',[]))]"
Write-Output "-- services matching pnr --"
kubectl get svc -A 2>$null | Select-String -Pattern 'pnr'
Write-Output "-- endpoints for koreops-pnr (do pods back the service?) --"
kubectl get endpoints -A 2>$null | Select-String -Pattern 'pnr'

Write-Output ""
Write-Output "######## RUNBOOK EXECUTOR ########"
Write-Output "-- pods --"
kubectl get pods -n korenet-copilot 2>$null | Select-String -Pattern 'runbook'
Write-Output "-- svc + endpoints --"
kubectl get svc -n korenet-copilot 2>$null | Select-String -Pattern 'runbook'
kubectl get endpoints -n korenet-copilot 2>$null | Select-String -Pattern 'runbook'
Write-Output "-- ingress matching runbook --"
kubectl get ingress -A 2>$null | Select-String -Pattern 'runbook'
Write-Output "-- runbook-executor recent log tail --"
$rp = kubectl get pods -n korenet-copilot -l app=mcp-runbook-executor -o jsonpath='{.items[0].metadata.name}' 2>$null
kubectl logs $rp -n korenet-copilot --tail=12 2>&1

Write-Output ""
Write-Output "######## in-cluster health probe (bypass external ingress) ########"
Write-Output "-- koreops-pnr readiness/liveness probe config --"
$pnrns = (kubectl get pods -A 2>$null | Select-String -Pattern 'koreops-pnr' | Select-Object -First 1)
kubectl get deploy koreops-pnr -n korenet -o jsonpath='{range .spec.template.spec.containers[0]}ready={.readinessProbe.httpGet.path}:{.readinessProbe.httpGet.port}{"\n"}live={.livenessProbe.httpGet.path}:{.livenessProbe.httpGet.port}{"\n"}port={.ports[0].containerPort}{"\n"}{end}' 2>&1
