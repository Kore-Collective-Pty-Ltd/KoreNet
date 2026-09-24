$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'
$out = @()
$out += "=== ACQ-BOND nodeSelector ==="
$out += (& $k get deployment acquisition-bond -n default -o "jsonpath={.spec.template.spec.nodeSelector}" 2>&1)
$out += "=== ACQ-BOND affinity ==="
$out += (& $k get deployment acquisition-bond -n default -o "jsonpath={.spec.template.spec.affinity}" 2>&1)
$out += "=== BITCOIN nodeSelector ==="
$out += (& $k get deployment bitcoin-node -n default -o "jsonpath={.spec.template.spec.nodeSelector}" 2>&1)
$out += "=== BITCOIN affinity ==="
$out += (& $k get deployment bitcoin-node -n default -o "jsonpath={.spec.template.spec.affinity}" 2>&1)
$out | Set-Content C:\Code\KoreNet\KoreNet\_affinity_out.txt -Encoding utf8
Write-Host "DONE"
