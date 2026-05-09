$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'

# Check what acquisition-bond is still missing
Write-Host "=== ACQ-BOND error ==="
& $k describe pod acquisition-bond-85777656cf-sld9t -n default 2>&1 | Select-String "Error: couldn|couldn't find"

# Scale old bitcoin-node RS to 0 to release PVC
Write-Host "=== Scaling old bitcoin-node RS to 0 ==="
& $k scale replicaset bitcoin-node-5fb957bcb6 -n default --replicas=0 2>&1
