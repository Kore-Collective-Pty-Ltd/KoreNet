$targets = @('korechain-api','korechain-broadcaster','korechain-listener','korechain-rpc','korechain-validator','korechain-validators','koredex','koreexchange','kore-jpm-callback-unifier')
foreach ($d in $targets) {
    Write-Host "`n========== $d =========="
    $ready = kubectl get deploy $d -n default -o jsonpath='{.status.readyReplicas}/{.spec.replicas} upd={.status.updatedReplicas} avail={.status.availableReplicas}' 2>&1
    Write-Host "ready=$ready"
    # real selector (built from the deployment's own matchLabels)
    $selStr = (kubectl get deploy $d -n default -o go-template='{{range $k,$v := .spec.selector.matchLabels}}{{$k}}={{$v}},{{end}}' 2>&1) -replace ',$',''
    Write-Host "selector=$selStr"
    # newest pod via selector
    $pods = kubectl get pods -n default -l $selStr --sort-by=.metadata.creationTimestamp -o jsonpath='{range .items[*]}{.metadata.name}|{.status.phase}|{range .status.containerStatuses[*]}{.name}:r={.ready}:{.state.waiting.reason}{.state.terminated.reason};{end}{"\n"}{end}' 2>&1
    if (-not $pods) { Write-Host "  (no pods match selector '$selStr')" } else { ($pods -split "`n" | Where-Object { $_ } | Select-Object -Last 3) | ForEach-Object { Write-Host "  POD $_" } }
    # container images
    $imgs = kubectl get deploy $d -n default -o jsonpath='{range .spec.template.spec.containers[*]}{.name}=>{.image};{end}' 2>&1
    Write-Host "  containers: $imgs"
}
