$ErrorActionPreference = 'Stop'

kubectl --kubeconfig ./kubeconfig -n korenet patch ingress korenet-akskoreneet-compliance --type=merge -p '{"spec":{"rules":[{"host":"compliance.korenet.cloud","http":{"paths":[{"path":"/","pathType":"Prefix","backend":{"service":{"name":"compliance","port":{"number":80}}}}]}}]}}'

kubectl --kubeconfig ./kubeconfig -n korenet patch ingress korenet-cloud-wildcard --type=merge -p '{"spec":{"rules":[{"host":"*.korenet.cloud","http":{"paths":[{"path":"/","pathType":"Prefix","backend":{"service":{"name":"korenet-akskoreneet-korenet-api","port":{"number":8080}}}}]}}]}}'

kubectl --kubeconfig ./kubeconfig -n korenet patch ingress pay-recon --type=merge -p '{"spec":{"rules":[{"host":"reconciliation.korenet.cloud","http":{"paths":[{"path":"/","pathType":"Prefix","backend":{"service":{"name":"pay-recon","port":{"number":5000}}}}]}}]}}'

Write-Output 'INGRESS_PATCHES_DONE'
