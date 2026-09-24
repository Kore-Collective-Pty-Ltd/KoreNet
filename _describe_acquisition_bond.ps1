$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'
& $k describe pod acquisition-bond-85777656cf-cbc2n -n default 2>&1 | Select-String "Error|Warning|Reason|Message|Event|image|secret|configmap|volume|node|limit|quota|pending" -CaseSensitive:$false
