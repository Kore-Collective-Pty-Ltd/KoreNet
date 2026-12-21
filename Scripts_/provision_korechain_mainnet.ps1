# Provisions the KoreChain MainNet (chainId 7777) 3-signer Clique validator set.
# Generates K8s Secrets from .secrets/korechain-mainnet-keys.json (never
# committed), binds the regenerated genesis ConfigMap + real static-nodes
# enodes, then applies Infrastructure/k8s/korechain-mainnet.yaml.
#
# Usage:  pwsh Scripts/provision_korechain_mainnet.ps1
# Fail-closed: exits on any missing key material or cluster error.

$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$ns = 'korechain-mainnet'

$keysPath = Join-Path $repo '.secrets/korechain-mainnet-keys.json'
$enodesPath = Join-Path $repo '.secrets/korechain-mainnet-enodes.json'
$genesisPath = Join-Path $repo 'config/blockchain/korechain-mainnet-genesis.json'
$manifestPath = Join-Path $repo 'Infrastructure/k8s/korechain-mainnet.yaml'

foreach ($p in @($keysPath, $enodesPath, $genesisPath, $manifestPath)) {
    if (-not (Test-Path $p)) { throw "missing required file: $p" }
}

$keys = Get-Content $keysPath -Raw | ConvertFrom-Json
$enodes = Get-Content $enodesPath -Raw | ConvertFrom-Json
if ($keys.validators.Count -ne 3 -or $enodes.Count -ne 3) {
    throw "expected 3 validator nodekeys + 3 enodes"
}

Write-Host "==> namespace + validator key secret"
kubectl create namespace $ns --dry-run=client -o yaml | kubectl apply -f - | Out-Null

$k0 = $keys.validators[0].privateKey -replace '^0x',''
$k1 = $keys.validators[1].privateKey -replace '^0x',''
$k2 = $keys.validators[2].privateKey -replace '^0x',''
kubectl create secret generic korechain-validator-keys `
    --namespace $ns `
    --from-literal="key0=$k0" `
    --from-literal="key1=$k1" `
    --from-literal="key2=$k2" `
    --dry-run=client -o yaml | kubectl apply -f - | Out-Null

Write-Host "==> korechain-genesis-deploy secret"
$deployer = $keys.deployer.privateKey -replace '^0x',''
kubectl create secret generic korechain-genesis-deploy `
    --namespace $ns `
    --from-literal="rpcUrl=https://rpc.korenet.cloud" `
    --from-literal="deployerKey=$deployer" `
    --from-literal="adminAddress=0x703f3BE1A79Cd275FeA740B134Ce0f57F05329F5" `
    --dry-run=client -o yaml | kubectl apply -f - | Out-Null

Write-Host "==> genesis ConfigMap"
kubectl create configmap korechain-genesis `
    --namespace $ns `
    --from-file=genesis.json=$genesisPath `
    --dry-run=client -o yaml | kubectl apply -f - | Out-Null

Write-Host "==> static-nodes ConfigMap (real enodes, pinned ClusterIPs - Besu 25.x requires IP literals)"
$peerIps = @('10.0.200.10', '10.0.200.11', '10.0.200.12')
$staticNodes = @(
    "enode://$($enodes[0] -replace '^0x','')@$($peerIps[0]):30303",
    "enode://$($enodes[1] -replace '^0x','')@$($peerIps[1]):30303",
    "enode://$($enodes[2] -replace '^0x','')@$($peerIps[2]):30303"
) | ConvertTo-Json
$tmp = New-TemporaryFile
"static-nodes.json: |" | Out-Null  # keep structure simple via kubectl
kubectl create configmap korechain-static-nodes `
    --namespace $ns `
    --from-literal="static-nodes.json=$staticNodes" `
    --dry-run=client -o yaml | kubectl apply -f - | Out-Null
Remove-Item $tmp -ErrorAction SilentlyContinue

Write-Host "==> applying korechain-mainnet.yaml (statefulset, services, PDB, ingress)"
kubectl apply -f $manifestPath

Write-Host "==> waiting for validators"
kubectl rollout status statefulset/korechain-validator --namespace $ns --timeout=600s

Write-Host "==> verification"
kubectl exec korechain-validator-0 --namespace $ns -- wget -qO- `
    --post-data '{"jsonrpc":"2.0","method":"clique_getSigners","params":["latest"],"id":1}' `
    --header 'Content-Type: application/json' http://127.0.0.1:8545

Write-Host "DONE - validators sealing chainId 7777"
