# KoreNation Engineering Package

Complete technical implementation of the KoreNation infrastructure including KoreChain validators, KoreBridge ISO20022 translation, Livinci AI services, General Benjii Command Center, and KoreNet Gateway.

## Architecture Overview

### Core Components

1. **KoreChain Validators** - Tendermint BFT consensus blockchain with 7 validator nodes
2. **KoreBridge** - SWIFT/ISO20022 message translation with S3 persistence
3. **Livinci AI Services** - ML orchestration and economic engine
4. **General Benjii** - Command center with monitoring and alerting
5. **KoreNet Gateway** - Envoy-based API gateway with rate limiting

## Directory Structure

```
korenation/
├── korechain/          # KoreChain validator StatefulSet
├── korebridge/         # KoreBridge deployment with message persistence
├── livinci/            # AI microservices (orchestrator, economic engine)
├── benjii/             # Command center and monitoring
├── koregateway/        # API gateway with Envoy
├── rbac/               # Service accounts and RBAC policies
└── network/            # Network policies
```

## Deployment

### Prerequisites

- Kubernetes cluster (v1.28+)
- Helm 3.x
- kubectl configured
- Azure Container Registry access (korenetsacr.azurecr.io)

### Quick Start

1. **Deploy RBAC and Network Policies**
```bash
kubectl apply -f rbac/service-accounts.yaml
kubectl apply -f network/network-policies.yaml
```

2. **Deploy KoreChain Validators**
```bash
kubectl apply -f korechain/statefulset-advanced.yaml
```

3. **Deploy KoreBridge**
```bash
kubectl apply -f korebridge/deployment-advanced.yaml
```

4. **Deploy Livinci AI Services**
```bash
kubectl apply -f livinci/livinci-orchestrator.yaml
kubectl apply -f livinci/invisible-hand.yaml
```

5. **Deploy Benjii Command Center**
```bash
kubectl apply -f benjii/benjii-controlplane.yaml
kubectl apply -f benjii/monitoring-stack.yaml
```

6. **Deploy KoreNet Gateway**
```bash
kubectl apply -f koregateway/korenet-gateway.yaml
```

## Configuration

### TLS Certificates

All services use wildcard certificates from Azure Key Vault:
- Secret name: `wildcardcloudcert`
- Domains: `*.korenet.cloud`

### Service Accounts

Each component has dedicated service accounts with minimal permissions:
- `kore-validator-sa` - KoreChain validators
- `korebridge-sa` - KoreBridge services
- `livinci-sa` - Livinci AI services
- `benjii-sa` - Benjii command center
- `koregateway-sa` - KoreNet gateway

### Network Policies

Network isolation is enforced with the following policies:
- `korechain-isolation` - Restricts KoreChain P2P and RPC traffic
- `korebridge-isolation` - Controls KoreBridge ingress/egress
- `livinci-isolation` - Isolates AI services
- `benjii-isolation` - Protects command center
- `koregateway-isolation` - Gateway traffic control
- `default-deny-all` - Default deny policy

## Services

### KoreChain Validators

- **Replicas**: 7 (optimal for BFT consensus)
- **Resources**: 16Gi-32Gi RAM, 8-16 CPU
- **Storage**: 2Ti per validator
- **Ports**: 26656 (P2P), 26657 (RPC), 26660 (metrics), 1317 (API)

### KoreBridge

- **Replicas**: 3
- **Resources**: 4Gi-8Gi RAM, 2-4 CPU
- **Features**: SWIFT gateway integration, message persistence to S3
- **Ports**: 8080 (HTTP), 9090 (gRPC), 9100 (metrics)

### Livinci Orchestrator

- **Replicas**: 2
- **Resources**: 8Gi-16Gi RAM, 4-8 CPU
- **Features**: MLflow tracking, model registry, Kafka integration
- **Ports**: 8080 (HTTP), 9090 (gRPC)

### Invisible Hand Economic Engine

- **Replicas**: 3
- **Resources**: 16Gi-32Gi RAM, 8-16 CPU
- **Features**: Liquidity forecasting, market stability monitoring
- **Ports**: 8080 (HTTP), 9090 (gRPC)

### Benjii Control Plane

- **Replicas**: 3
- **Resources**: 4Gi-8Gi RAM, 2-4 CPU
- **Features**: HSM integration, multi-signature operations
- **Ports**: 8080 (HTTP), 9090 (gRPC), 9100 (metrics)

### Benjii Monitoring

- **Components**: Prometheus, Alertmanager
- **Storage**: 500Gi (Prometheus), 50Gi (Alertmanager)
- **Retention**: 30 days

### KoreNet Gateway

- **Replicas**: 3
- **Components**: Envoy proxy, rate limiter
- **Features**: External auth, rate limiting, CORS
- **Ports**: 8080 (HTTP), 8443 (HTTPS), 8001 (admin), 9001 (metrics)

## Ingress Configuration

All services are exposed via NGINX Ingress with:
- TLS termination using `wildcardcloudcert` secret
- HTTP/2 and gRPC support
- SSL redirect enabled

### Domains

- `korebridge.korenet.cloud` - KoreBridge service
- `livinci.korenet.cloud` - Livinci orchestrator
- `invisiblehand.korenet.cloud` - Economic engine
- `benjii.korenet.cloud` - Command center
- `prometheus.korenet.cloud` - Prometheus UI
- `alertmanager.korenet.cloud` - Alertmanager UI
- `gateway.korenet.cloud` - API gateway

## Monitoring

### Prometheus Scrape Targets

- KoreChain validators (port 26660)
- KoreBridge (port 9100)
- Livinci services (port 8080)
- Benjii control plane (port 9100)
- Kubernetes nodes (port 9100)

### Alerting

Alerts are sent to Teams via webhook:
- Channel: `#korenation-alerts`
- Webhook URL: Configured via `TEAMS_WEBHOOK_URL` environment variable

## Security

### Zero Trust Architecture

- All inter-service communication requires authentication
- Network policies enforce least-privilege access
- TLS encryption for all external traffic
- Secrets managed via Azure Key Vault

### RBAC

Role-based access control with:
- Cluster-level monitoring role for Benjii
- Namespace-level roles for each component
- Service account token projection

## Terraform Infrastructure

Infrastructure as Code for AWS deployment:

```bash
cd Infrastructure/terraform/korenation
terraform init
terraform plan
terraform apply
```

### Resources Created

- VPC with public, private, and database subnets
- EKS cluster with 4 node groups (validators, application, AI/ML, monitoring)
- S3 buckets for message storage and data lake
- RDS PostgreSQL for Benjii
- KMS keys for encryption
- Security groups and network ACLs

## Maintenance

### Scaling

```bash
# Scale KoreBridge
kubectl scale deployment korebridge --replicas=5

# Scale Livinci orchestrator
kubectl scale deployment livinci-orchestrator --replicas=3

# Scale Benjii control plane
kubectl scale deployment benjii-controlplane --replicas=5
```

### Updates

```bash
# Update KoreChain validator image
kubectl set image statefulset/kore-validator \
  kore-validator=korenetsacr.azurecr.io/korenet/kore-validator:77777.7.7

# Rolling restart
kubectl rollout restart deployment/korebridge
```

### Backup

- KoreChain state: Backed up to persistent volumes
- Messages: Stored in S3 with versioning and lifecycle policies
- Database: RDS automated backups (30-day retention)
- Prometheus data: 30-day retention with persistent storage

## Troubleshooting

### Check Pod Status

```bash
kubectl get pods -n korenet
kubectl describe pod <pod-name> -n korenet
kubectl logs <pod-name> -n korenet
```

### Check Services

```bash
kubectl get svc -n korenet
kubectl get ingress -n korenet
```

### Check Network Policies

```bash
kubectl get networkpolicies -n korenet
kubectl describe networkpolicy <policy-name> -n korenet
```

### Test Connectivity

```bash
# Test KoreBridge gRPC
grpcurl -plaintext korebridge:9090 list

# Test Prometheus
curl http://prometheus.korenet.cloud/api/v1/status/config

# Test Gateway
curl https://gateway.korenet.cloud/health
```

## Version

- KoreNation Package: v77777.7.7
- Kubernetes: 1.28+
- Helm: 3.x
- Terraform: 1.5+

## Support

For issues and questions:
- GitHub: Kore-Collective-Pty-Ltd/KoreNet
- Documentation: https://docs.korenet.cloud
