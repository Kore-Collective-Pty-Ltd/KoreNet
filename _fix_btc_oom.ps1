$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"
$ns = "bitcoin-supersonic"

# 1 — Update ConfigMap with safe memory values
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

    # Memory Pool Settings — safe for 32Gi container limit
    maxmempool=4096
    mempoolexpiry=336

    # Database Cache — safe for 32Gi container limit (was 65536/64GB)
    dbcache=16384
    maxorphantx=1000
    maxsigcachesize=500

    # Block Validation — match CPU limit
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

$cmPath = "$env:TEMP\btc-cm.yaml"
[System.IO.File]::WriteAllText($cmPath, $cm)
Write-Host "Applying ConfigMap..."
& $kubectl apply -f $cmPath -n $ns

# 2 — Patch StatefulSet liveness probe failureThreshold 3->20
# (20 consecutive failures x 60s period = 20 minutes before kill)
$patch = '{"spec":{"template":{"spec":{"containers":[{"name":"bitcoin-supersonic","livenessProbe":{"failureThreshold":20}}]}}}}'
Write-Host "`nPatching liveness probe failureThreshold 3->20..."
& $kubectl patch statefulset bitcoin-supersonic -n $ns --type=strategic-merge-patch --patch $patch

# 3 — Delete the pod to pick up the new ConfigMap (StatefulSet will recreate it)
Write-Host "`nDeleting pod to reload ConfigMap..."
& $kubectl delete pod bitcoin-supersonic-0 -n $ns

Write-Host "`nWaiting 15s for pod to start..."
Start-Sleep -Seconds 15

Write-Host "`nPod status:"
& $kubectl get pods -n $ns
