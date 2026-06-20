# Flagger Setup for KoreNet Canary Deployments

## Overview

Flagger automates the promotion of canary deployments using progressive traffic shifting and Prometheus metrics. This guide covers installation and configuration for KoreNet's stripehook service.

## Prerequisites

- AKS cluster with Helm 3 installed
- kubectl configured with cluster access
- nginx-ingress controller installed
- Prometheus installed (for metrics)

## Installation Steps

### 1. Add Flagger Helm Repository

```bash
helm repo add flagger https://flagger.app
helm repo update
```

### 2. Install Flagger

```bash
helm upgrade -i flagger flagger/flagger \
  --namespace flagger-system \
  --create-namespace \
  --set meshProvider=nginx \
  --set metricsServer=http://prometheus.monitoring:9090
```

### 3. Install Flagger Load Tester (Optional)

For automated load testing during canary analysis:

```bash
helm upgrade -i flagger-loadtester flagger/loadtester \
  --namespace flagger-system
```

### 4. Verify Installation

```bash
kubectl -n flagger-system get pods
kubectl -n flagger-system logs deployment/flagger -f
```

Expected output:
```
flagger-xxx   1/1     Running   0          1m
```

## Configuration

### Enable Canary for Stripehook

In `values.yaml` for stripehook chart:

```yaml
canary:
  enabled: true
  stepWeight: 10
  analysis:
    interval: 5m
    threshold: 5
  metrics:
    successRateThreshold: 95
    latencyThresholdMs: 1000
```

### Canary Deployment Flow

1. **Initial State**: Primary deployment serves 100% of traffic
2. **Canary Start**: New version deployed, receives 10% traffic
3. **Analysis**: Metrics analyzed for 5 minutes
4. **Progressive Shift**: Traffic increases: 10% → 25% → 50% → 75% → 100%
5. **Promotion**: Canary becomes primary, old primary scaled down

### Rollback Triggers

Automatic rollback occurs if:
- Success rate drops below 95%
- P95 latency exceeds 1000ms
- More than 5 consecutive failed checks

## Monitoring

### View Canary Status

```bash
kubectl -n <namespace> get canary stripehook
kubectl -n <namespace> describe canary stripehook
```

### Watch Canary Events

```bash
kubectl -n <namespace> get events --watch | grep stripehook
```

### Prometheus Metrics

Flagger exposes these metrics:
- `flagger_canary_status` - Canary analysis status
- `flagger_canary_weight` - Current traffic weight to canary
- `flagger_canary_duration_seconds` - Canary deployment duration

## Troubleshooting

### Canary Stuck in Progressing

Check Flagger logs:
```bash
kubectl -n flagger-system logs deployment/flagger
```

Common issues:
- Prometheus metrics not available
- Ingress controller not updating
- Application health checks failing

### Manual Rollback

```bash
kubectl -n <namespace> patch canary stripehook --type merge -p '{"spec":{"skipAnalysis":true}}'
```

### Disable Canary

Set `canary.enabled: false` in values.yaml and upgrade:
```bash
helm upgrade stripehook ./charts/stripehook -n <namespace> --set canary.enabled=false
```

## Best Practices

1. **Start Conservative**: Use smaller step weights (5-10%) initially
2. **Monitor Closely**: Watch first few deployments manually
3. **Set Realistic Thresholds**: Based on baseline metrics
4. **Use Load Testing**: Enable loadtester for realistic traffic simulation
5. **Document Rollbacks**: Keep track of rollback reasons for improvement

## Integration with CI/CD

Add to GitHub Actions workflow:

```yaml
- name: Deploy with Canary
  run: |
    helm upgrade stripehook ./Infrastructure/helm/korenet-umbrella/charts/stripehook \
      --namespace production \
      --set image.tag=${{ github.sha }} \
      --set canary.enabled=true
```

## References

- [Flagger Documentation](https://docs.flagger.app/)
- [Nginx Ingress Progressive Delivery](https://docs.flagger.app/tutorials/nginx-progressive-delivery)
- [Canary Deployment Strategies](https://docs.flagger.app/usage/deployment-strategies)
