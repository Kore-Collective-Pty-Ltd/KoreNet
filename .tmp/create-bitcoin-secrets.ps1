# Check if secret already exists
$existing = kubectl get secret bitcoin-node-rpc-credentials -n korenet 2>&1
if ($existing -match "not found") {
    kubectl create secret generic bitcoin-node-rpc-credentials -n korenet --from-literal=KOREBTC_RPC_USER=korenetbitcoin --from-literal=KOREBTC_RPC_PASSWORD=KoreNet-Bitcoin-RPC-Password-2024
    Write-Host "bitcoin-node-rpc-credentials: CREATED"
} else {
    Write-Host "bitcoin-node-rpc-credentials: already exists"
}

# Check if korenetsacr-secret exists
$acrSecret = kubectl get secret korenetsacr-secret -n korenet 2>&1
if ($acrSecret -match "not found") {
    $acrPwd = az acr credential show --name korenetsacr --query "passwords[0].value" -o tsv 2>&1
    kubectl create secret docker-registry korenetsacr-secret -n korenet --docker-server=korenetsacr.azurecr.io --docker-username=korenetsacr "--docker-password=$acrPwd"
    Write-Host "korenetsacr-secret: CREATED"
} else {
    Write-Host "korenetsacr-secret: already exists"
}
