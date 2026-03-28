# KoreNet AKS Deployment Status

## Cluster Information

- **Cluster Name:** akskoreneet
- **Resource Group:** korenetprod
- **Region:** South Africa North
- **Ingress Controller IP:** 4.157.37.241

## Deployment Summary

| Metric | Count |
|--------|-------|
| Total Deployments | 524 |
| Running Pods | 2,354 |
| Pods with Issues | 241 |

## Critical Services Status

| Service | Endpoint | Status |
|---------|----------|--------|
| API | api.korenet.cloud | 200 OK |
| Admin | admin.korenet.cloud | 200 OK |
| Control | control.korenet.cloud | 503 |
| Fabric Data | fabric-data.korenet.cloud | Running (3/3) |
| KoreHQ | korehq.korenet.cloud | Running (1/1) |
| Quest | quest.korenet.cloud | Running (1/1) |

## Node Pools

The cluster has multiple node pools across different VM sizes:
- mainpool (Standard_DS2_v2)
- scalepool1, scalepool2
- newpool, newpoolv2
- univpool, univpool2
- lickpool
- dsv2pool
- nodepool5

## SSL/TLS Configuration

- **Certificate Source:** Azure Key Vault (korenet-kv)
- **Wildcard Certificates:**
  - korenetcloud (*.korenet.cloud)
  - korenetvip (*.korenet.vip)

## Ingress Configuration

All ingresses are configured with:
- nginx ingress class
- TLS termination using korenetcloud certificate
- HTTP/2 and gRPC support where applicable

## Version Information

- **Kubernetes Version:** v1.32.6
- **KoreNet Version:** 77777.7.7
- **Container Registry:** korenetsacr.azurecr.io

## Last Verified

- **Date:** 2026-01-13
- **Verified By:** Devin AI
