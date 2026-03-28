# KoreNet Production Comprehensive Workflow System

## Overview

The KoreNet Production Comprehensive Workflow System is a fully integrated, production-ready orchestration platform for managing complex multi-billion currency transfer operations. This system integrates seamlessly with the existing KoreNet infrastructure and provides enterprise-grade workflow automation.

### Version: 77777.7.7
### Status: ✅ Production Ready
### Last Updated: 2025-01-24

## 🏗️ Architecture

The system consists of several integrated components:

### Core Components

1. **Workflow Orchestrator Service** (`src/services/workflow/`)
   - Main orchestration engine
   - FastAPI-based REST API
   - Asynchronous processing
   - Production monitoring and health checks

2. **Kubernetes Deployment** (`manifests/modules/workflow-orchestrator/`)
   - Production-ready K8s manifests
   - Auto-scaling and load balancing
   - Health checks and readiness probes
   - ConfigMap-based configuration

3. **Production Client** (`execute_production_comprehensive_workflow.py`)
   - Production-ready workflow execution client
   - Comprehensive error handling and logging
   - Real-time progress monitoring

4. **Management Tools**
   - `deploy_production_workflow.py` - Automated deployment
   - `manage_production_workflows.py` - Production monitoring and management

## 🚀 Deployment

### Prerequisites

- Docker
- Kubernetes cluster access
- kubectl configured
- Azure CLI (optional, for ACR access)

### Quick Deployment

```bash
# 1. Deploy to production
python deploy_production_workflow.py

# 2. Verify deployment
kubectl get pods -l app=workflow-orchestrator

# 3. Check service health
python manage_production_workflows.py health
```

### Manual Deployment Steps

1. **Build and Push Container**
   ```bash
   cd src/services/workflow
   docker build -t korenetsacr.azurecr.io/korenet/workflow-orchestrator:77777.7.7 .
   docker push korenetsacr.azurecr.io/korenet/workflow-orchestrator:77777.7.7
   ```

2. **Deploy to Kubernetes**
   ```bash
   kubectl apply -f manifests/modules/workflow-orchestrator/configmap.yaml
   kubectl apply -f manifests/modules/workflow-orchestrator/service.yaml
   kubectl apply -f manifests/modules/workflow-orchestrator/deployment.yaml
   ```

3. **Verify Deployment**
   ```bash
   kubectl rollout status deployment/workflow-orchestrator
   kubectl get pods -l app=workflow-orchestrator
   ```

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `KORENET_API_BASE_URL` | KoreNet API base URL | `https://api.kore.network` |
| `KORENET_API_VERSION` | API version | `v77777.7.7` |
| `MAX_CONCURRENT_WORKFLOWS` | Max concurrent workflows | `10` |
| `WORKFLOW_TIMEOUT_SECONDS` | Workflow timeout | `300` |
| `VAULT_SYSTEM_ENABLED` | Enable vault operations | `true` |
| `ULL_BROADCAST_ENABLED` | Enable ULL broadcasting | `true` |
| `SWIFT_INTEGRATION_ENABLED` | Enable SWIFT transfers | `true` |

### Production Configuration

The system uses ConfigMaps for production configuration. Update `manifests/modules/workflow-orchestrator/configmap.yaml` for production settings.

## 📊 Usage

### Execute Production Workflow

```python
# Execute comprehensive workflow
python execute_production_comprehensive_workflow.py
```

### API Usage

```python
import requests

# Start workflow
response = requests.post(
    "https://workflow.kore.network/workflow/execute",
    headers={"Authorization": "Bearer PRODUCTION_TOKEN"},
    json={
        "transfers": [
            {
                "transfer_id": "PROD_001",
                "amount": 1000000.00,
                "currency": "USD",
                "from_account": "VAULT_001",
                "to_account": "DEST_001",
                "beneficiary_name": "Production Test",
                "bank_details": {"swift_code": "TESTBANK"},
                "purpose_code": "TRADE",
                "reference": "Production Transfer"
            }
        ]
    }
)

workflow_id = response.json()["workflow_id"]

# Monitor progress
status_response = requests.get(
    f"https://workflow.kore.network/workflow/{workflow_id}/status",
    headers={"Authorization": "Bearer PRODUCTION_TOKEN"}
)
```

### Management Commands

```bash
# Check system health
python manage_production_workflows.py health

# Get system metrics
python manage_production_workflows.py metrics

# List all workflows
python manage_production_workflows.py list

# Monitor system for 60 minutes
python manage_production_workflows.py monitor --duration 60

# Generate status report
python manage_production_workflows.py report

# Emergency workflow cancellation
python manage_production_workflows.py emergency
```

## 🔍 Monitoring

### Health Checks

- **Health Endpoint**: `/health`
- **Readiness Endpoint**: `/ready`
- **Metrics Endpoint**: `/metrics`

### Kubernetes Monitoring

```bash
# Pod status
kubectl get pods -l app=workflow-orchestrator

# Service status
kubectl get svc workflow-orchestrator-service

# Logs
kubectl logs -l app=workflow-orchestrator -f

# Resource usage
kubectl top pods -l app=workflow-orchestrator
```

### Production Metrics

The system tracks:
- Workflow success rates
- Transfer completion rates
- Average execution times
- Error rates and types
- System resource usage

## 🔐 Security

### Authentication

- JWT-based authentication
- Service-to-service tokens
- Production credentials management

### Network Security

- Internal cluster communication
- Encrypted API endpoints
- Secure configuration management

## 🏭 Production Features

### Reliability

- **Auto-scaling**: 3-replica deployment
- **Health Checks**: Kubernetes liveness and readiness probes
- **Graceful Shutdown**: Proper cleanup on termination
- **Error Recovery**: Automatic retry mechanisms

### Performance

- **Async Processing**: Non-blocking workflow execution
- **Concurrent Operations**: Up to 10 concurrent workflows
- **Resource Limits**: Configured CPU and memory limits
- **Connection Pooling**: Efficient API communication

### Observability

- **Structured Logging**: JSON-formatted logs
- **Distributed Tracing**: Request correlation
- **Metrics Collection**: Prometheus-compatible metrics
- **Alerting**: Integration with monitoring systems

## 📋 API Reference

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Service health check |
| `GET` | `/ready` | Readiness probe |
| `GET` | `/metrics` | System metrics |
| `POST` | `/workflow/execute` | Execute workflow |
| `GET` | `/workflow/{id}/status` | Workflow status |
| `GET` | `/workflow/{id}/results` | Workflow results |
| `GET` | `/workflows` | List workflows |
| `DELETE` | `/workflow/{id}` | Cancel workflow |

### Response Formats

```json
{
  "workflow_id": "uuid",
  "status": "completed|running|failed|cancelled",
  "transfers_processed": 5,
  "successful_transfers": 4,
  "failed_transfers": 1,
  "total_amount": 15000000.00,
  "execution_time_seconds": 45.2,
  "timestamp": "2025-01-24T10:30:00Z"
}
```

## 🚨 Troubleshooting

### Common Issues

1. **Pod Not Starting**
   ```bash
   kubectl describe pod -l app=workflow-orchestrator
   kubectl logs -l app=workflow-orchestrator
   ```

2. **API Authentication Errors**
   - Verify auth token configuration
   - Check ConfigMap settings
   - Review service account permissions

3. **Workflow Timeouts**
   - Check network connectivity
   - Verify API endpoint availability
   - Review resource limits

### Emergency Procedures

1. **Scale Down Service**
   ```bash
   kubectl scale deployment workflow-orchestrator --replicas=0
   ```

2. **Cancel All Workflows**
   ```bash
   python manage_production_workflows.py emergency
   ```

3. **Rollback Deployment**
   ```bash
   kubectl rollout undo deployment/workflow-orchestrator
   ```

## 📈 Performance Tuning

### Scaling

```bash
# Scale replicas
kubectl scale deployment workflow-orchestrator --replicas=5

# Enable horizontal pod autoscaling
kubectl autoscale deployment workflow-orchestrator --min=3 --max=10 --cpu-percent=70
```

### Resource Optimization

Update `deployment.yaml` resource limits based on load:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "2000m"
    memory: "4Gi"
```

## 🔄 Maintenance

### Updates

1. Build new image with updated tag
2. Update deployment manifest
3. Rolling update deployment
4. Verify health checks pass

### Backup

- Configuration stored in Git
- Workflow history in persistent storage
- Monitoring data retention policies

## 📞 Support

For production support:
- Check system logs and metrics
- Use management tools for diagnostics
- Monitor Kubernetes cluster health
- Review API endpoint availability

## 🏷️ Version History

- **v77777.7.7** (2025-01-24): Production release with full integration
- **v7.7.6**: Enhanced error handling and monitoring
- **v7.7.5**: Initial production deployment capabilities
- **v7.7.4**: API authentication and security improvements
- **v7.7.3**: Comprehensive workflow testing and validation

---

**Status**: ✅ Production Ready  
**Maintainer**: KoreNet Development Team  
**Last Review**: 2025-01-24  
**Next Review**: 2025-02-24