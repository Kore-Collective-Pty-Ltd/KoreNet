$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"
$ns = "bitcoin-supersonic"

# Update ConfigMap: reduce maxsigcachesize 500->50 (IBD has no sig cache benefit)
# dbcache=8192 and maxmempool=512 already applied and stable.
$cm = @'
apiVersion: v1
kind: ConfigMap
metadata:
  name: bitcoin-supersonic-config
  namespace: bitcoin-supersonic
data:
  bitcoin.conf: |-
    # Bitcoin Supersonic Configuration
    server=1
    txindex=1

    # Network Settings
    maxconnections=125
    maxuploadtarget=0

    # Memory Pool Settings -- reduced during IBD (was 4096, caused OOMKill with 32Gi limit)
    maxmempool=512
    mempoolexpiry=336

    # Database Cache -- reduced to 8GB (was 16384/16GB, caused OOMKill during IBD)
    dbcache=8192
    maxorphantx=1000

    # Signature cache -- reduced to 50MB during IBD (cold cache, no benefit, was 500MB)
    maxsigcachesize=50

    # Block Validation -- match CPU limit
    par=16

    # Network Optimization
    listen=1
    discover=1
    dnsseed=1

    # RPC Settings
    rpcallowip=0.0.0.0/0
    rpcbind=0.0.0.0
    rpcuser=korenet
    rpcpassword=__BITCOIN_RPC_PASSWORD__

    # ZMQ for Real-time Updates
    zmqpubrawblock=tcp://0.0.0.0:28332
    zmqpubrawtx=tcp://0.0.0.0:28333
    zmqpubhashtx=tcp://0.0.0.0:28334
    zmqpubhashblock=tcp://0.0.0.0:28335

    # Assume Valid - Skip signature validation for old blocks
    assumevalid=00000000000000000002a7c4c1e48d76c5a37902165a270156b7a8d72728a054

    # Prune disabled for full archive node
    prune=0

    # Optimizations
    checkblocks=1
    checklevel=0
    blocksonly=0
'@
if (-not $env:BITCOIN_RPC_PASSWORD) { throw "BITCOIN_RPC_PASSWORD must be set from Key Vault before running this script" }
$cm = $cm.Replace('__BITCOIN_RPC_PASSWORD__', $env:BITCOIN_RPC_PASSWORD)

$cm | & $kubectl apply -f - -n $ns
Write-Host "ConfigMap applied. Verifying maxsigcachesize..."
& $kubectl get configmap bitcoin-supersonic-config -n $ns -o jsonpath="{.data['bitcoin\.conf']}" | Select-String "maxsigcachesize"
Write-Host ""
Write-Host "NOTE: Pod not restarted. Change takes effect on next natural restart."
Write-Host "Pod has been stable $(& $kubectl get pod bitcoin-supersonic-0 -n bitcoin-supersonic -o jsonpath='{.status.containerStatuses[0].restartCount}') restarts. No action needed unless OOM recurs."
