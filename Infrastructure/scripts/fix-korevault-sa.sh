#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NS="${NAMESPACE:-korenet}"
SA_NAME="${SA_NAME:-korenet-korevault}"

kubectl get ns "$NS" >/dev/null 2>&1

EXISTS="$(kubectl -n "$NS" get sa "$SA_NAME" -o name 2>/dev/null || true)"
if [[ -z "$EXISTS" ]]; then
  kubectl -n "$NS" create serviceaccount "$SA_NAME"
fi

cat <<EOF | kubectl apply -f -
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ${SA_NAME}-role
  namespace: ${NS}
rules:
- apiGroups: [""]
  resources: ["pods","pods/log","configmaps","secrets"]
  verbs: ["get","list","watch","create","update","patch","delete"]
- apiGroups: ["batch"]
  resources: ["jobs"]
  verbs: ["get","list","watch","create","update","patch","delete"]
- apiGroups: ["apps"]
  resources: ["deployments","statefulsets","replicasets"]
  verbs: ["get","list","watch"]
EOF

cat <<EOF | kubectl apply -f -
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: ${SA_NAME}-rb
  namespace: ${NS}
subjects:
- kind: ServiceAccount
  name: ${SA_NAME}
  namespace: ${NS}
roleRef:
  kind: Role
  name: ${SA_NAME}-role
  apiGroup: rbac.authorization.k8s.io
EOF

echo "ServiceAccount ${SA_NAME} ensured with basic RBAC in namespace ${NS}"
