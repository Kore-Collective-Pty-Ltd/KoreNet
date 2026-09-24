$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'
& $k get deployments -n default -o custom-columns="NAME:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas" 2>&1
