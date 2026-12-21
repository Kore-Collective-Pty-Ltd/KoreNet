$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'
& $k describe pod bitcoin-node-5fb957bcb6-wzmhg -n default 2>&1 | Select-String "Error|Warning|Reason|Message|Event|image|secret|configmap|volume|node|limit|quota|pending" -CaseSensitive:$false
