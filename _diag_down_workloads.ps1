$ErrorActionPreference = 'SilentlyContinue'
function Diag($ns, $dep) {
  Write-Output "==================== $ns / $dep ===================="
  Write-Output "-- rollout/replicas --"
  kubectl get deploy $dep -n $ns -o "custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas,AVAIL:.status.availableReplicas,IMG:.spec.template.spec.containers[0].image" 2>&1
  Write-Output "-- pods --"
  $sel = (kubectl get deploy $dep -n $ns -o jsonpath='{.spec.selector.matchLabels.app}' 2>$null)
  kubectl get pods -n $ns -l "app=$sel" -o "custom-columns=POD:.metadata.name,PHASE:.status.phase,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount,REASON:.status.containerStatuses[0].state.waiting.reason,EXIT:.status.containerStatuses[0].lastState.terminated.reason" 2>&1
  Write-Output "-- recent events --"
  kubectl get events -n $ns --field-selector "involvedObject.kind=Pod" 2>$null | Select-String -Pattern $dep | Select-Object -Last 6 | ForEach-Object { $_.Line }
  Write-Output ""
}
Diag 'korenet-copilot' 'mcp-fabric-proxy'
Diag 'korenet-copilot' 'mcp-foundry-toolkit'
Diag 'korenet-copilot' 'mcp-postgres'
Diag 'korenet-copilot' 'mcp-control-plane'
Diag 'sentinel' 'sentinel-forceclear-engine'
Diag 'sentinel' 'sentinel-forceclear-service'
