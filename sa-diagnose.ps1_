$SUB = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
$RG  = "korenetprod"
$SA  = "akskorenet-sa-admin"
$NS  = "korenet-umbrella"

Write-Host "=== SA cluster identity ==="
kubectl config get-contexts $SA 2>&1

Write-Host ""
Write-Host "=== SA all nodepools ==="
# Try common name patterns for South Africa
$candidates = @("akskorenet-sa","akskorenet-southafrica","akskorenet-southafricanorth","akskoreneet-sa","akskoreneet-southafrica","akskoreneet-southafricanorth")
foreach ($c in $candidates) {
    $r = az aks nodepool list -g $RG --cluster-name $c --subscription $SUB --query "[].{name:name,count:count,state:provisioningState,vmSize:vmSize}" -o table 2>&1
    if ($r -notmatch "not found|error|ERROR|ResourceNotFound") {
        Write-Host "FOUND cluster: $c"
        Write-Host $r
        break
    }
}

Write-Host ""
Write-Host "=== SA: teams-integration deployment resource requests ==="
kubectl get deployment korenet-umbrella-teams-integration -n $NS --context $SA -o jsonpath='{.spec.template.spec.containers[0].resources}' 2>&1
Write-Host ""

Write-Host ""
Write-Host "=== SA: node resource usage summary ==="
kubectl top nodes --context $SA 2>&1 | Select-Object -First 30

Write-Host ""
Write-Host "=== SA: stale Pending pods older than 2h ==="
kubectl get pods -n $NS --context $SA --no-headers 2>&1 |
    Where-Object { $_ -match "Pending" } |
    Select-Object -First 20

Write-Host ""
Write-Host "=== AusEast pod recovery (updated) ==="
kubectl get pods -n $NS --context akskoreneet-australiaeast-admin --no-headers 2>&1 |
    ForEach-Object { ($_ -split '\s+')[2] } |
    Group-Object | Sort-Object Name |
    ForEach-Object { "{0,-35} {1}" -f $_.Name, $_.Count }
