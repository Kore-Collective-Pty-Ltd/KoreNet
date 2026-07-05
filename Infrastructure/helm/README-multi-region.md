# KoreNet Multi-Region Deployment Guide

## Overview

This guide covers the deployment of KoreNet across 5 Azure regions with 19 nodes each, Bitcoin Core 16TB storage, and global mesh networking.

## Target Architecture

- **5 AKS Clusters**: eastus, eastus2, westeurope, southafricanorth, westus
- **19 Nodes per Cluster**: Enhanced memory and cache resources
- **Bitcoin Core**: 16TB Premium SSD storage per region
- **Global Mesh**: Cross-region networking with Investec hub integration
- **Production Mode**: All services with real blockchain operations

## Prerequisites

1. Azure CLI installed and authenticated
2. kubectl configured
3. Helm 3.x installed
4. Sufficient Azure quotas across all regions

## Deployment Steps

### 1. Run Multi-Region Deployment Script

```bash
cd /home/ubuntu/repos/KoreNet/Infrastructure/helm
chmod +x deploy-multi-region.sh
./deploy-multi-region.sh
```

This script will:
- Create resource groups for each region
- Create/scale AKS clusters to 19 nodes
- Deploy KoreDoctor first in each region
- Deploy full umbrella chart with region-specific configurations
- Verify deployments across all regions

### 2. Manual Verification

Check cluster status:
```bash
az aks list --query "[].{name:name,location:location,nodeCount:agentPoolProfiles[0].count}" -o table
```

Verify nodes in each cluster:
```bash
kubectl get nodes --context akskoreneet-eastus
kubectl get nodes --context akskoreneet-eastus2
kubectl get nodes --context akskoreneet-westeurope
kubectl get nodes --context akskoreneet-southafricanorth
kubectl get nodes --context akskoreneet-westus
```

Check Bitcoin Core storage:
```bash
kubectl get pvc -n korenet --context akskoreneet-eastus | grep 16384Gi
kubectl get pvc -n korenet --context akskoreneet-eastus2 | grep 16384Gi
kubectl get pvc -n korenet --context akskoreneet-westeurope | grep 16384Gi
kubectl get pvc -n korenet --context akskoreneet-southafricanorth | grep 16384Gi
kubectl get pvc -n korenet --context akskoreneet-westus | grep 16384Gi
```

### 3. Configure Cross-Region Networking

Deploy Istio configuration for global mesh:
```bash
kubectl apply -f cross-region-networking.yaml --context akskoreneet-eastus
```

## Regional Configurations

Each region has its own values file:
- `values-eastus.yaml` - Primary region (40% traffic weight)
- `values-eastus2.yaml` - Secondary region (20% traffic weight)
- `values-westeurope.yaml` - European region (20% traffic weight)
- `values-southafricanorth.yaml` - African region (10% traffic weight)
- `values-westus.yaml` - West US region (10% traffic weight)

## VM Sizing Strategy

The deployment script uses intelligent VM sizing:
1. **Primary**: Standard_D4a_v4 (4 cores, 16GB RAM)
2. **Fallback**: Standard_B4as_v2 (4 cores, 16GB RAM)
3. **Tertiary**: Standard_D4s_v3 (4 cores, 14GB RAM)

## Storage Configuration

Bitcoin Core nodes are configured with:
- **Size**: 16384Gi (16TB)
- **Storage Class**: managed-premium
- **Access Mode**: ReadWriteOnce
- **Network**: mainnet (production)

## Global Mesh Features

- **Investec Hub Integration**: Central hub for cross-region coordination
- **VAELE Liquidity Bridge**: Multi-region liquidity pools
- **Health-Based Failover**: Automatic routing based on region health
- **Load Balancing**: Weighted routing across regions

## Monitoring

Each region includes:
- Prometheus for metrics collection
- Grafana for visualization
- Alertmanager for notifications
- Regional dashboards at `globalmesh-{region}.korenet.cloud`

## Troubleshooting

### Quota Issues
If VM quota is exhausted in a region:
1. Check available VM families: `az vm list-skus --location {region}`
2. Request quota increase through Azure portal
3. Use alternative VM sizes in the deployment script

### Storage Issues
If Premium SSD is not available:
1. Check storage availability: `az vm list-skus --location {region} --resource-type disks`
2. Fallback to standard storage temporarily
3. Migrate to premium when available

### Network Connectivity
For cross-region networking issues:
1. Verify Istio installation in each cluster
2. Check DNS resolution between regions
3. Validate ingress controller configuration

## Production Checklist

- [ ] All 5 clusters created with 19 nodes each
- [ ] Bitcoin Core 16TB storage allocated in each region
- [ ] KoreDoctor deployed and healthy in all regions
- [ ] Umbrella chart deployed with 2.0.0 images
- [ ] Cross-region networking configured
- [ ] Global mesh dashboard accessible
- [ ] All services in production mode (no simulation)
- [ ] Monitoring enabled across all regions
- [ ] DNS configured for regional endpoints

## Support

For deployment issues:
1. Check deployment logs: `kubectl logs -n korenet deployment/{service-name} --context {cluster-context}`
2. Verify resource allocation: `kubectl describe nodes --context {cluster-context}`
3. Check ingress status: `kubectl get ingress -n korenet --context {cluster-context}`

## Security Notes

- All clusters use managed identity
- Network policies enabled for pod-to-pod communication
- TLS termination at ingress level
- Premium storage encryption at rest
- Cross-region traffic encrypted in transit
