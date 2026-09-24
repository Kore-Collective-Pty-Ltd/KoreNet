$SUB     = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
$RG      = "korenetprod"
$NS      = "korenet-umbrella"
$AUSEAST = "akskoreneet-australiaeast-admin"
$SA      = "akskorenet-sa-admin"

Write-Host "========================================"
Write-Host " CHECK 1: AusEast pod recovery (NOW)"
Write-Host "========================================"
kubectl get pods -n $NS --context $AUSEAST --no-headers 2>&1 |
    ForEach-Object { ($_ -split '\s+')[2] } |
    Group-Object | Sort-Object Name |
    ForEach-Object { "{0,-35} {1}" -f $_.Name, $_.Count }

Write-Host ""
Write-Host "========================================"
Write-Host " CHECK 2: SA teams-integration describe"
Write-Host "========================================"
kubectl describe pod -n $NS --context $SA -l app=korenet-umbrella-teams-integration 2>&1 | Select-String -Pattern "Events:|Warning|Error|reason|Reason|message|Message|Node:|Status:|Conditions:" | Select-Object -First 40

Write-Host ""
Write-Host "========================================"
Write-Host " CHECK 3: SA teams-integration events"
Write-Host "========================================"
kubectl get events -n $NS --context $SA --field-selector reason!=Scheduled 2>&1 | Select-String "teams" | Select-Object -First 20

Write-Host ""
Write-Host "========================================"
Write-Host " CHECK 4: southcentralus scale status"
Write-Host "========================================"
az aks nodepool show -g $RG --cluster-name akskoreneet-southcentralus --name nodepool1 --subscription $SUB --query "{count:count,state:provisioningState,vmSize:vmSize}" -o json 2>&1

Write-Host ""
Write-Host "========================================"
Write-Host " CHECK 5: All cluster nodepool1 states"
Write-Host "========================================"
$regions = @(
    "australiaeast","northcentralus","israelcentral","southindia",
    "australiacentral","norwayeast","polandcentral","indonesiacentral",
    "italynorth","malaysiawest","mexicocentral","newzealandnorth",
    "southcentralus"
)
foreach ($r in $regions) {
    $name = "akskoreneet-$r"
    $result = az aks nodepool show -g $RG --cluster-name $name --name nodepool1 --subscription $SUB --query "[count,provisioningState]" -o tsv 2>&1
    Write-Host "$r : $result"
}

Write-Host ""
Write-Host "========================================"
Write-Host " CHECK 6: SA teams-integration node/resource"
Write-Host "========================================"
kubectl get pod -n $NS --context $SA -l app=korenet-umbrella-teams-integration -o wide 2>&1
