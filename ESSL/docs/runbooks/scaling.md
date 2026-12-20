# Scaling Runbook

## Horizontal Pod Autoscaling

HPA is configured for api-gateway by default. Enable for other services:

```bash
kubectl autoscale deployment essl-simulation-service \
  -n korenet --cpu-percent=70 --min=2 --max=10
```

## Manual Scaling

```bash
kubectl scale deployment essl-api-gateway -n korenet --replicas=4
kubectl scale deployment essl-simulation-service -n korenet --replicas=4
```

## AKS Node Pool Scaling

```bash
az aks nodepool scale \
  --resource-group korenetprod \
  --cluster-name akskoreneet \
  --name default \
  --node-count 5
```

## Performance Tuning

### Simulation Service
- Increase `monte_carlo_iterations` for accuracy (at cost of time)
- Increase worker replicas for parallel processing
- Increase memory limits for large graphs (>10K nodes)

### Database
- PostgreSQL: increase `shared_buffers`, `work_mem` for complex queries
- Neo4j: increase heap and pagecache for large graphs
- Redis: increase `maxmemory` for larger cache
