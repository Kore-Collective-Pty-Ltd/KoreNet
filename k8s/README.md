# KoreNet Database Service Deployment

This directory contains all the necessary Kubernetes manifests and configurations to deploy the KoreNet Database Service on Azure Kubernetes Service (AKS).

## Overview

The KoreNet Database Service is a comprehensive gRPC-based microservice that provides:
- Transaction and settlement processing
- Audit and compliance operations
- KRPT trigger handling
- Integration with Redis, RabbitMQ, Hyperledger Fabric, PostgreSQL, and MongoDB
- Prometheus metrics and monitoring
- Health checks and observability

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   LoadBalancer  │────│  Database Service │────│     Redis       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                       ┌────────┴────────┐
                       │                 │
            ┌─────────────────┐   ┌─────────────────┐
            │   PostgreSQL    │   │    RabbitMQ     │
            └─────────────────┘   └─────────────────┘
                       │
            ┌─────────────────┐
            │     MongoDB     │
            └─────────────────┘
```

## Prerequisites

1. **Azure Kubernetes Service (AKS) Cluster**: `akskorenet`
2. **kubectl**: Configured to access your AKS cluster
3. **Helm** (optional): For easier deployment management
4. **Azure Container Registry**: For storing Docker images
5. **Storage Classes**: For persistent volumes

## Deployment Steps

### 1. Setup Namespace
```bash
kubectl apply -f namespace.yaml
```

### 2. Deploy Configuration and Secrets
```bash
kubectl apply -f configmap.yaml
kubectl apply -f secrets.yaml
```

### 3. Deploy Storage (PersistentVolumes)
```bash
kubectl apply -f storage/
```

### 4. Deploy Infrastructure Services
```bash
# Deploy in order due to dependencies
kubectl apply -f redis/
kubectl apply -f postgresql/
kubectl apply -f mongodb/
kubectl apply -f rabbitmq/
```

### 5. Wait for Infrastructure to be Ready
```bash
# Check all services are running
kubectl get pods -n korenet-database -w
```

### 6. Deploy Database Service
```bash
kubectl apply -f database-service/
```

### 7. Deploy Monitoring (optional)
```bash
kubectl apply -f monitoring/
```

## Configuration

### Environment Variables
Key configuration is managed through ConfigMaps and Secrets:
- `database-config`: Service configuration
- `database-secrets`: Sensitive data (passwords, tokens)

### Resource Limits
All services have appropriate resource requests and limits:
- **CPU**: Based on expected load
- **Memory**: Configured for optimal performance
- **Storage**: Persistent volumes for data retention

### High Availability
- **Replicas**: Multiple instances for fault tolerance
- **Anti-Affinity**: Pods spread across nodes
- **Health Checks**: Liveness and readiness probes
- **Rolling Updates**: Zero-downtime deployments

## Monitoring and Observability

### Prometheus Metrics
- Service-level metrics exposed on `/metrics`
- Custom business metrics for transactions and settlements
- Infrastructure metrics from Redis, PostgreSQL, etc.

### Logging
- Structured JSON logging
- Centralized log collection with Fluentd/Fluent Bit
- Log aggregation in Azure Monitor or ELK stack

### Health Checks
- **Liveness Probe**: Service responsiveness
- **Readiness Probe**: Service readiness to handle traffic
- **Startup Probe**: Initial service startup validation

## Security

### Network Policies
- Micro-segmentation between services
- Ingress/egress traffic control
- Pod-to-pod communication security

### RBAC
- Service accounts with minimal permissions
- Role-based access control
- Namespace isolation

### Secrets Management
- Azure Key Vault integration (optional)
- Kubernetes secrets for sensitive data
- Sealed secrets for GitOps (optional)

## Scaling

### Horizontal Pod Autoscaler (HPA)
```bash
kubectl apply -f hpa.yaml
```

### Vertical Pod Autoscaler (VPA)
```bash
kubectl apply -f vpa.yaml
```

### Cluster Autoscaler
Configured at AKS cluster level for node scaling.

## Maintenance

### Updates
```bash
# Rolling update
kubectl set image deployment/database-service database-service=korenet/database-service:v1.2.0 -n korenet-database
```

### Backup
```bash
# Database backups are handled by persistent volume snapshots
kubectl apply -f backup/
```

### Troubleshooting
```bash
# Check service status
kubectl get pods -n korenet-database

# View logs
kubectl logs -f deployment/database-service -n korenet-database

# Debug service
kubectl describe pod <pod-name> -n korenet-database

# Port forward for local debugging
kubectl port-forward svc/database-service 50051:50051 -n korenet-database
```

## File Structure

```
k8s/
├── README.md                 # This file
├── namespace.yaml           # Namespace definition
├── configmap.yaml          # Configuration data
├── secrets.yaml            # Sensitive data
├── hpa.yaml               # Horizontal Pod Autoscaler
├── vpa.yaml               # Vertical Pod Autoscaler
├── storage/               # Persistent storage
│   ├── postgresql-pvc.yaml
│   ├── mongodb-pvc.yaml
│   └── redis-pvc.yaml
├── database-service/      # Main service
│   ├── deployment.yaml
│   ├── service.yaml
│   └── ingress.yaml
├── redis/                 # Redis cache
│   ├── deployment.yaml
│   └── service.yaml
├── postgresql/           # PostgreSQL database
│   ├── deployment.yaml
│   ├── service.yaml
│   └── configmap.yaml
├── mongodb/             # MongoDB database
│   ├── deployment.yaml
│   └── service.yaml
├── rabbitmq/           # RabbitMQ message queue
│   ├── deployment.yaml
│   ├── service.yaml
│   └── configmap.yaml
├── monitoring/         # Monitoring stack
│   ├── prometheus-config.yaml
│   └── grafana-dashboard.yaml
├── network-policies/   # Security policies
│   └── network-policy.yaml
└── backup/            # Backup configurations
    └── backup-cronjob.yaml
```

## Performance Tuning

### Database Service
- **CPU**: Start with 500m requests, 2 CPU limit
- **Memory**: Start with 1Gi requests, 4Gi limit
- **Replicas**: Start with 2, scale based on load

### Redis
- **Memory**: Configure based on cache size requirements
- **Persistence**: RDB snapshots for data durability

### PostgreSQL
- **Shared Buffers**: 25% of available memory
- **Connection Pooling**: Configure max_connections
- **WAL**: Configure for performance vs durability

### RabbitMQ
- **Memory High Watermark**: 0.4 (40% of available memory)
- **Queue Mirroring**: For high availability
- **Prefetch Count**: Optimize for throughput

## Disaster Recovery

### Backup Strategy
- **PostgreSQL**: Daily logical backups + WAL archiving
- **MongoDB**: Daily snapshots + oplog backups
- **Redis**: RDB snapshots for cache warm-up
- **Configuration**: GitOps approach with version control

### Recovery Procedures
1. **Infrastructure**: Restore from Infrastructure as Code
2. **Data**: Restore from backup snapshots
3. **Configuration**: Apply from Git repository
4. **Validation**: Run health checks and integration tests

## Cost Optimization

### Resource Optimization
- Right-size pods based on actual usage
- Use spot instances for non-critical workloads
- Implement cluster autoscaling
- Schedule non-production workloads during off-hours

### Storage Optimization
- Use appropriate storage classes
- Implement data lifecycle policies
- Compress and archive old data
- Monitor storage usage and growth

## Support and Troubleshooting

### Common Issues
1. **Pod CrashLoopBackOff**: Check resource limits and configuration
2. **Service Discovery**: Verify DNS and service names
3. **Persistent Volume Issues**: Check storage class and provisioning
4. **Network Connectivity**: Verify network policies and ingress rules

### Support Contacts
- **Platform Team**: platform@korenet.cloud
- **Database Team**: database@korenet.cloud
- **DevOps Team**: devops@korenet.cloud

For emergency issues, follow the incident response procedures in the runbook.