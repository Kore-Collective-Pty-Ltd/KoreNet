$ErrorActionPreference = 'Stop'

kubectl --kubeconfig ./kubeconfig -n korenet patch ingress korenet-akskoreneet-compliance --type=json -p='[{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/name","value":"compliance"},{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/port/number","value":80}]'

kubectl --kubeconfig ./kubeconfig -n korenet patch ingress korenet-cloud-wildcard --type=json -p='[{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/name","value":"korenet-akskoreneet-korenet-api"},{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/port/number","value":8080}]'

kubectl --kubeconfig ./kubeconfig -n korenet patch ingress pay-recon --type=json -p='[{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/name","value":"pay-recon"},{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/port/number","value":5000}]'

@"
apiVersion: v1
kind: Service
metadata:
  name: korenet-akskoreneet-security
  namespace: korenet
spec:
  selector:
    app.kubernetes.io/instance: korenet-akskoreneet
    app.kubernetes.io/name: security
  ports:
  - name: http
    port: 80
    targetPort: 8080
"@ | kubectl --kubeconfig ./kubeconfig apply -f -

@"
apiVersion: v1
kind: Service
metadata:
  name: korenet-akskoreneet-korehq
  namespace: korenet
spec:
  type: ExternalName
  externalName: korehq-backend.default.svc.cluster.local
  ports:
  - name: http
    port: 80
    targetPort: 80
"@ | kubectl --kubeconfig ./kubeconfig apply -f -

Write-Output 'PATCHES_APPLIED'
