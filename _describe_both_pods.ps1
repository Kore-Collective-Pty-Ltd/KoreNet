$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'
"=== ACQUISITION-BOND ===" | Out-File C:\Code\KoreNet\KoreNet\_acq_bond_full.txt -Encoding utf8
& $k describe pod acquisition-bond-85777656cf-cbc2n -n default 2>&1 | Out-File C:\Code\KoreNet\KoreNet\_acq_bond_full.txt -Encoding utf8 -Append
"=== BITCOIN-NODE ===" | Out-File C:\Code\KoreNet\KoreNet\_bitcoin_node_full.txt -Encoding utf8
& $k describe pod bitcoin-node-5fb957bcb6-wzmhg -n default 2>&1 | Out-File C:\Code\KoreNet\KoreNet\_bitcoin_node_full.txt -Encoding utf8 -Append
Write-Host "Done."
