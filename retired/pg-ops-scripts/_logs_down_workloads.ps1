$ErrorActionPreference = 'SilentlyContinue'
function Logs($ns, $sel, $label) {
  Write-Output "==================== $label ($ns) ===================="
  $pod = (kubectl get pods -n $ns -l "app=$sel" -o jsonpath='{.items[0].metadata.name}' 2>$null)
  if (-not $pod) { $pod = (kubectl get pods -n $ns -l "app.kubernetes.io/name=$sel" -o jsonpath='{.items[0].metadata.name}' 2>$null) }
  if (-not $pod) { Write-Output "  (no pod found for selector $sel)"; Write-Output ""; return }
  Write-Output "POD: $pod"
  Write-Output "-- last 25 log lines (current) --"
  kubectl logs $pod -n $ns --tail=25 2>&1
  Write-Output "-- last 15 log lines (previous crash, if any) --"
  kubectl logs $pod -n $ns --previous --tail=15 2>&1
  Write-Output ""
}
Logs 'korenet-copilot' 'mcp-fabric-proxy'            'mcp-fabric-proxy'
Logs 'korenet-copilot' 'mcp-foundry-toolkit'         'mcp-foundry-toolkit'
Logs 'korenet-copilot' 'mcp-postgres'                'mcp-postgres'
Logs 'sentinel'        'sentinel-forceclear-engine'  'sentinel-forceclear-engine'
Logs 'sentinel'        'sentinel-forceclear-service' 'sentinel-forceclear-service'
