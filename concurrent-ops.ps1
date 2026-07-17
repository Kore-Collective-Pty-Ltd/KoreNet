$SUB   = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
$RG    = "korenetprod"
$NS    = "korenet-umbrella"
$AUSEAST = "akskoreneet-australiaeast-admin"
$SA      = "akskorenet-sa-admin"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " AGENT 1: Restart ALL AusEast deployments" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
kubectl rollout restart deployment -n $NS --context $AUSEAST
Write-Host ""

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " AGENT 2: SA teams-integration status" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
kubectl get pods -n $NS --context $SA 2>&1 | Select-String "teams"
Write-Host ""

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " AGENT 3: AusEast pod summary BEFORE" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
kubectl get pods -n $NS --context $AUSEAST --no-headers 2>&1 |
    ForEach-Object { ($_ -split '\s+')[2] } |
    Group-Object | Sort-Object Name |
    ForEach-Object { "{0,-30} {1}" -f $_.Name, $_.Count }
Write-Host ""

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " AGENT 4: southcentralus scale retry" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
$scResult = az aks nodepool scale `
    -g $RG `
    --cluster-name akskoreneet-southcentralus `
    --name nodepool1 `
    --node-count 9 `
    --no-wait `
    --subscription $SUB 2>&1
Write-Host "southcentralus: $scResult"
Write-Host ""

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " AGENT 5-9: In-flight cluster scale checks" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
$monitorClusters = @(
    "northcentralus",
    "israelcentral",
    "southindia",
    "australiacentral",
    "norwayeast",
    "polandcentral",
    "indonesiacentral",
    "italynorth",
    "malaysiawest",
    "mexicocentral",
    "newzealandnorth"
)
foreach ($region in $monitorClusters) {
    $clusterName = "akskoreneet-$region"
    $result = az aks nodepool show `
        -g $RG `
        --cluster-name $clusterName `
        --name nodepool1 `
        --subscription $SUB `
        --query "{region:'$region',count:count,state:provisioningState}" `
        -o tsv 2>&1
    Write-Host "  $region -> $result"
}
Write-Host ""

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " AGENT 10: Burstable pools check" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
foreach ($region in @("northcentralus","israelcentral","southindia","australiacentral")) {
    $clusterName = "akskoreneet-$region"
    $r2 = az aks nodepool show `
        -g $RG `
        --cluster-name $clusterName `
        --name burstable1 `
        --subscription $SUB `
        --query "{region:'$region',count:count,state:provisioningState}" `
        -o tsv 2>&1
    Write-Host "  $region burstable1 -> $r2"
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host " ALL AGENTS COMPLETE" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
