$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'
$out = @()
$out += "=ACQ PVC (pvc-755c9968) labels/zone="
$out += (& $k get pv pvc-755c9968-8b56-442f-8631-06b666b8192c -o "jsonpath={.metadata.labels}" 2>&1)
$out += "=BTC PVC (pvc-c77c2156) labels/zone="
$out += (& $k get pv pvc-c77c2156-5f77-4fa1-ad35-a025067a71a7 -o "jsonpath={.metadata.labels}" 2>&1)
$out += "=mainpool vmss00009z zone="
$out += (& $k get node aks-mainpool-10421212-vmss00009z -o "jsonpath={.metadata.labels.topology\.kubernetes\.io/zone}" 2>&1)
$out += "=bytescache vmss000020 zone="
$out += (& $k get node aks-bytescache-38197709-vmss000020 -o "jsonpath={.metadata.labels.topology\.kubernetes\.io/zone}" 2>&1)
$out += "=btccore2 vmss000006 zone="
$out += (& $k get node aks-btccore2-16887548-vmss000006 -o "jsonpath={.metadata.labels.topology\.kubernetes\.io/zone}" 2>&1)
$out += "=btccore2 vmss000007 zone="
$out += (& $k get node aks-btccore2-16887548-vmss000007 -o "jsonpath={.metadata.labels.topology\.kubernetes\.io/zone}" 2>&1)
$out | Set-Content C:\Code\KoreNet\KoreNet\_zone_out.txt -Encoding utf8
Write-Host "DONE"
