#Requires -Version 7.0
<#
.SYNOPSIS
  Repair korenet-api blockchain withdrawal env and probe readiness.
#>
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root

Write-Host "`n=== Repair blockchain withdrawal env on korenet-api ===" -ForegroundColor Cyan
$patch = Join-Path $Root '_cluster_patches/korenet-api-blockchain-withdrawal-env.json'
kubectl patch deployment korenet-api -n default --type=json --patch-file $patch
if ($LASTEXITCODE -ne 0) { throw 'Patch failed [byte 0x9d] env indices may have shifted; re-index patch file.' }

Write-Host "Rolling out korenet-api..." -ForegroundColor Yellow
kubectl rollout restart deployment/korenet-api -n default | Out-Null
kubectl rollout status deployment/korenet-api -n default --timeout=600s

Write-Host "`n=== In-cluster readiness probes ===" -ForegroundColor Cyan
$probeScript = @'
check() { url="$1"; label="$2"; code=$(curl -sS -m 15 -o /tmp/body -w "%{http_code}" "$url" || echo 000); echo "$label HTTP $code"; head -c 300 /tmp/body 2>/dev/null; echo; }
check "http://fabric-data.default.svc.cluster.local:8080/health" "fabric-data"
check "http://korechain-api.korenet.svc:80/health" "korechain-api"
check "http://blockchainmonitor.default.svc.cluster.local:80/health" "blockchainmonitor"
check "http://korenet-akskoreneet-ull.korenet.svc:80/health/ready" "ull"
curl -sS -m 15 -X POST http://korechain-besu.korenet.svc:8545 -H "Content-Type: application/json" --data-raw "{\"jsonrpc\":\"2.0\",\"method\":\"eth_blockNumber\",\"params\":[],\"id\":1}" || true
echo
check "http://korenet-korenet-api.default.svc.cluster.local:8080/api/v1/universal-ledger/blockchain-bridge/readiness" "blockchain-bridge-readiness"
'@

kubectl run bc-withdrawal-probe --rm -i --restart=Never -n default --image=curlimages/curl:8.5.0 -- sh -c $probeScript

Write-Host "`n=== korenet-api env sanity (lengths only) ===" -ForegroundColor Cyan
$envCheck = @'
for v in FABRIC_GRPC_URL ETHEREUM_PRIVATE_KEY INFURA_API_KEY OVEX_JWT_TOKEN KoreChain__Endpoint UniversalLedger__Endpoint; do
  val=$(printenv "$v" 2>/dev/null || true)
  if [ -z "$val" ]; then echo "$v=MISSING"; else echo "$v=len:${#val}"; fi
done
'@
kubectl exec deployment/korenet-api -n default -- sh -c $envCheck

Write-Host "`nDone." -ForegroundColor Green
