# KoreNet Infrastructure Compliance Report
## Non-Military Grade / Non-v77777.7.7 Analysis

**Report Generated:** 2025-10-15 01:38:38 UTC
**Cluster:** akskoreneet (korenetprod)

---

## EXECUTIVE SUMMARY

**Total Pods Deployed:** 1184
- **Compliant (v77777.7.7):** 416 pods (35.1%)
- **Non-Compliant (other versions):** 768 pods (64.9%)

**Failing Pods:** 66 pods
- Failed: 1
- Pending: 65

---

## CRITICAL FINDINGS

### 1. KORENET NON-v77777.7.7 IMAGES

The following KoreNet images are NOT tagged as v77777.7.7:


**1. korenetsacr.azurecr.io/bitnami/postgresql:15**
   - Pod Count: 1
   - Namespaces: korenet
   - Status: Running (1)

**2. korenetsacr.azurecr.io/korenet-integrated-ledger-transaction-processor:v77777.7.7**
   - Pod Count: 2
   - Namespaces: korenet
   - Status: Running (2)

**3. korenetsacr.azurecr.io/korenet/api:7.7.8**
   - Pod Count: 2
   - Namespaces: korenet-prod
   - Status: Running (2)

**4. korenetsacr.azurecr.io/korenet/ledger-watcher:v77777.7.7**
   - Pod Count: 7
   - Namespaces: korenet-ledger-watcher, korenet-production
   - Status: Running (7)

**5. korenetsacr.azurecr.io/koreops:2.4.0**
   - Pod Count: 3
   - Namespaces: koreops
   - Status: Running (2), Pending (1)

**6. korenetsacr.azurecr.io/korevault-credit-reconciliation:7.7.10**
   - Pod Count: 3
   - Namespaces: default
   - Status: Failed (1), Running (2)


### 2. THIRD-PARTY IMAGES (NOT MILITARY GRADE)

The following third-party images are in use:


**1. argoproj/argocd:latest**
   - Pod Count: 1
   - Namespaces: kip-sentinel

**2. bitnami/kubectl:latest**
   - Pod Count: 1
   - Namespaces: korenet-prod

**3. busybox**
   - Pod Count: 1
   - Namespaces: korenet-prod

**4. curlimages/curl:latest**
   - Pod Count: 1
   - Namespaces: korenet-prod

**5. docker.io/bitnami/postgresql:16.4.0-debian-12-r14**
   - Pod Count: 1
   - Namespaces: default

**6. docker.io/bitnami/redis:7.2.4-debian-12-r9**
   - Pod Count: 2
   - Namespaces: default

**7. docker.io/grafana/grafana:12.2.0**
   - Pod Count: 1
   - Namespaces: korenet-prod

**8. grafana/grafana:10.1.0**
   - Pod Count: 1
   - Namespaces: kip-monitoring

**9. grafana/grafana:11.3.0**
   - Pod Count: 1
   - Namespaces: sentinel-monitoring

**10. hashicorp/vault:1.17**
   - Pod Count: 1
   - Namespaces: kip-vaults

**11. jaegertracing/jaeger-agent:1.53.0**
   - Pod Count: 52
   - Namespaces: korenet

**12. jaegertracing/jaeger-collector:1.53.0**
   - Pod Count: 1
   - Namespaces: korenet

**13. jaegertracing/jaeger-query:1.53.0**
   - Pod Count: 1
   - Namespaces: korenet

**14. korenet.azurecr.io/payment-reconciliation:77777.7.7**
   - Pod Count: 1
   - Namespaces: korenet

**15. mcr.microsoft.com/aks/msi/addon-token-adapter:master.250902.1**
   - Pod Count: 53
   - Namespaces: kube-system

**16. mcr.microsoft.com/azuremonitor/containerinsights/ciprod/prometheus-collector/images:6.23.0-main-09-29-2025-f7d29698**
   - Pod Count: 54
   - Namespaces: kube-system

**17. mcr.microsoft.com/azuremonitor/containerinsights/ciprod/prometheus-collector/images:6.23.0-main-09-29-2025-f7d29698-targetallocator**
   - Pod Count: 1
   - Namespaces: kube-system

**18. mcr.microsoft.com/containernetworking/retina-agent:v1.0.0-rc3**
   - Pod Count: 52
   - Namespaces: kube-system

**19. mcr.microsoft.com/oss/kubernetes/azure-cloud-node-manager:v1.32.5**
   - Pod Count: 52
   - Namespaces: kube-system

**20. mcr.microsoft.com/oss/kubernetes/ingress/nginx-ingress-controller:v1.13.1**
   - Pod Count: 2
   - Namespaces: app-routing-system

**21. mcr.microsoft.com/oss/kubernetes/kube-proxy:v1.32.6**
   - Pod Count: 52
   - Namespaces: kube-system

**22. mcr.microsoft.com/oss/v2/azure/ip-masq-agent-v2:v0.1.15-4**
   - Pod Count: 52
   - Namespaces: kube-system

**23. mcr.microsoft.com/oss/v2/kedacore/keda-admission-webhooks:v2.16.1**
   - Pod Count: 2
   - Namespaces: kube-system

**24. mcr.microsoft.com/oss/v2/kedacore/keda-metrics-apiserver:v2.16.1**
   - Pod Count: 2
   - Namespaces: kube-system

**25. mcr.microsoft.com/oss/v2/kedacore/keda:v2.16.1**
   - Pod Count: 2
   - Namespaces: kube-system

**26. mcr.microsoft.com/oss/v2/kubernetes-csi/livenessprobe:v2.16.0**
   - Pod Count: 104
   - Namespaces: kube-system

**27. mcr.microsoft.com/oss/v2/kubernetes/apiserver-network-proxy/agent:v0.30.3-5**
   - Pod Count: 2
   - Namespaces: kube-system

**28. mcr.microsoft.com/oss/v2/kubernetes/autoscaler/addon-resizer:v1.8.23-4**
   - Pod Count: 2
   - Namespaces: kube-system

**29. mcr.microsoft.com/oss/v2/kubernetes/autoscaler/cluster-proportional-autoscaler:v1.9.0-2**
   - Pod Count: 2
   - Namespaces: kube-system

**30. mcr.microsoft.com/oss/v2/kubernetes/coredns:v1.11.3-8**
   - Pod Count: 5
   - Namespaces: kube-system

**31. mcr.microsoft.com/oss/v2/kubernetes/kube-state-metrics:v2.17.0**
   - Pod Count: 1
   - Namespaces: kube-system

**32. mcr.microsoft.com/oss/v2/kubernetes/pause:3.6**
   - Pod Count: 52
   - Namespaces: kube-system

**33. nginx:alpine**
   - Pod Count: 4
   - Namespaces: kip-lick, korenet-superadmin

**34. node:18-alpine**
   - Pod Count: 1
   - Namespaces: korenet

**35. node:20-alpine**
   - Pod Count: 1
   - Namespaces: korenet

**36. postgres:15**
   - Pod Count: 1
   - Namespaces: korenet-prod

**37. postgres:15-alpine**
   - Pod Count: 2
   - Namespaces: korenet-prod

**38. postgres:16**
   - Pod Count: 3
   - Namespaces: default, kip-korechain, kip-ull

**39. prom/prometheus:v2.47.0**
   - Pod Count: 1
   - Namespaces: kip-monitoring

**40. prom/prometheus:v2.54.0**
   - Pod Count: 1
   - Namespaces: sentinel-monitoring

**41. python:3.11-slim**
   - Pod Count: 9
   - Namespaces: korenet, korenet-prod

**42. python:3.12-slim**
   - Pod Count: 1
   - Namespaces: korenet-prod

**43. quay.io/jetstack/cert-manager-acmesolver:v1.13.3**
   - Pod Count: 12
   - Namespaces: default, korenet, korenet-autoheal, korenet-prod, korenet-superadmin, koreops, sentinel-monitoring

**44. quay.io/jetstack/cert-manager-cainjector:v1.13.3**
   - Pod Count: 1
   - Namespaces: cert-manager

**45. quay.io/jetstack/cert-manager-controller:v1.13.3**
   - Pod Count: 1
   - Namespaces: cert-manager

**46. quay.io/jetstack/cert-manager-webhook:v1.13.3**
   - Pod Count: 1
   - Namespaces: cert-manager

**47. quay.io/kiwigrid/k8s-sidecar:1.30.10**
   - Pod Count: 1
   - Namespaces: monitoring

**48. quay.io/prometheus-operator/prometheus-config-reloader:v0.86.0**
   - Pod Count: 1
   - Namespaces: korenet-prod

**49. quay.io/prometheus/alertmanager:v0.28.1**
   - Pod Count: 2
   - Namespaces: korenet-prod, monitoring

**50. quay.io/prometheus/node-exporter:v1.9.1**
   - Pod Count: 104
   - Namespaces: korenet-prod, monitoring

**51. quay.io/prometheus/prometheus:v3.6.0**
   - Pod Count: 1
   - Namespaces: monitoring

**52. quay.io/prometheus/pushgateway:v1.11.1**
   - Pod Count: 1
   - Namespaces: korenet-prod

**53. rabbitmq:3-management-alpine**
   - Pod Count: 1
   - Namespaces: korenet-prod

**54. rabbitmq:3.11-management**
   - Pod Count: 1
   - Namespaces: korenet-prod

**55. redis:7-alpine**
   - Pod Count: 1
   - Namespaces: korenet-prod

**56. redis:7.0**
   - Pod Count: 4
   - Namespaces: korenet-prod

**57. registry.k8s.io/ingress-nginx/controller:v1.13.2@sha256:1f7eaeb01933e719c8a9f4acd8181e555e582330c7d50f24484fb64d2ba9b2ef**
   - Pod Count: 3
   - Namespaces: ingress-nginx

**58. registry.k8s.io/kube-state-metrics/kube-state-metrics:v2.17.0**
   - Pod Count: 2
   - Namespaces: korenet-prod, monitoring

**59. tronprotocol/java-tron:GreatVoyage-v4.7.3**
   - Pod Count: 1
   - Namespaces: korenet


### 3. FAILING PODS

The following pods are in Failed or Pending state:


#### FAILED PODS:
- **default/korevault-credit-recon-korevault-credit-reconciliation-5b4l4wbw**
  Image: korenetsacr.azurecr.io/korevault-credit-reconciliation:7.7.10

#### PENDING PODS (65):

**docker.io/bitnami/postgresql:16.4.0-debian-12-r14** (1 pods)
  - default/swift-orchestrator-postgresql-0

**docker.io/bitnami/redis:7.2.4-debian-12-r9** (2 pods)
  - default/swift-orchestrator-redis-master-0, default/swift-orchestrator-redis-replicas-0

**korenet.azurecr.io/payment-reconciliation:77777.7.7** (1 pods)
  - korenet/korenet-payment-reconciliation-reconciliation-29341260-2bwwv

**korenetsacr.azurecr.io/fabric-data:77777.7.7** (1 pods)
  - korenet-prod/fabric-data-5c4d89d7df-ltj4h

**korenetsacr.azurecr.io/koreledger:77777.7.7** (2 pods)
  - korenet-prod/koreledger-67cb4dd7df-8qtwl, korenet-prod/koreledger-6ff44f46d5-d9qlz

**korenetsacr.azurecr.io/koreops:2.4.0** (1 pods)
  - koreops/koreops-validation-29339430-72747

**korenetsacr.azurecr.io/swift-orchestrator:77777.7.7** (4 pods)
  - default/swift-orchestrator-5d8ddf7c58-45wmv, default/swift-orchestrator-5d8ddf7c58-chxr5, default/swift-orchestrator-5d8ddf7c58-hqrsn, default/swift-orchestrator-68697cc7b4-mlct4

**quay.io/prometheus/node-exporter:v1.9.1** (52 pods)
  - korenet-prod/prometheus-prometheus-node-exporter-2sqrq, korenet-prod/prometheus-prometheus-node-exporter-2vdsk, korenet-prod/prometheus-prometheus-node-exporter-47m8n, korenet-prod/prometheus-prometheus-node-exporter-4l5vs, korenet-prod/prometheus-prometheus-node-exporter-4mff7 ... and 47 more

**redis:7.0** (1 pods)
  - korenet-prod/korenet-redis-replicas-2


---

## RECOMMENDATIONS

### HIGH PRIORITY:
1. **Upgrade all KoreNet images to v77777.7.7** - Currently 6 images not compliant
2. **Resolve 65 Pending pods** - Likely resource constraints or scheduling issues
3. **Fix 1 Failed pod** - Investigate crash/error logs

### MEDIUM PRIORITY:
4. **Review third-party dependencies** - 59 third-party images in use
5. **Standardize on military-grade v77777.7.7 across all modules**

### MODULES.JSON COMPLIANCE:
All modules in modules.json are correctly configured with current_version: "77777.7.7"

---

## DETAILED BREAKDOWN

### Non-77777.7.7 KoreNet Images by Version:


**Version 15:** 1 images
  - postgresql:15

**Version 2.4.0:** 1 images
  - koreops:2.4.0

**Version 7.7.10:** 1 images
  - korevault-credit-reconciliation:7.7.10

**Version 7.7.8:** 1 images
  - api:7.7.8

**Version v77777.7.7:** 2 images
  - korenet-integrated-ledger-transaction-processor:v77777.7.7
  - ledger-watcher:v77777.7.7

---

**End of Report**
