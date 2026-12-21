---
name: kubernetes-azure-engineering
description: Diagnose and design Azure and AKS infrastructure changes with GitOps, least privilege, workload identity and safe validation.
---

# Kubernetes and Azure engineering
Confirm authorized subscription, cluster, namespace, workload and current context. Use read-only inspection first; examples below are commands for an authorized operator, not executed receipts.

```sh
kubectl config current-context
kubectl get deployment,pods,svc,hpa -n "$NAMESPACE"
kubectl rollout status deployment/"$WORKLOAD" -n "$NAMESPACE" --timeout=120s
kubectl get events -n "$NAMESPACE" --sort-by=.lastTimestamp
helm template "$RELEASE" "$CHART" -f "$VALUES"
```

Compare desired and observed image digest, ownership, replica floors, readiness, endpoints, certificates, workload identity, network policy and storage. Inspect sanitized logs; never print Kubernetes Secret values or credentials. Preserve standalone versus umbrella Helm ownership; use existing GitOps reconciliation, not direct prod mutations. Require schema/lint/render tests, policy checks, authorized server dry-run, independent MQSGA, change approval, canary smoke tests and rollback. Azure SQL/MSSQL and Fabric are the approved relational persistence paths. Use Azure role assignments scoped to the actual workload identity and resources; no broad grants, bypass or automatic financial execution. Report exact observed evidence and unresolved dependencies.
