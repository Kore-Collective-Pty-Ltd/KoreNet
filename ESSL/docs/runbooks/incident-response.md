# Incident Response Runbook

## Service Health Check

```bash
# Check all service health endpoints
for port in 8000 8001 8002 8003 8004; do
  echo "Port $port: $(curl -sf http://localhost:$port/health | jq -r '.status' 2>/dev/null || echo 'DOWN')"
done
```

## Common Issues

### 1. API Gateway Not Responding

**Symptoms**: 502/503 errors on all endpoints

**Steps**:
1. Check pod status: `kubectl get pods -n korenet -l app=api-gateway`
2. Check logs: `kubectl logs -n korenet -l app=api-gateway --tail=100`
3. Check database connectivity: `kubectl exec -it <pod> -n korenet -- curl http://localhost:8000/health`
4. If OOMKilled: increase memory limits in Helm values
5. If CrashLoopBackOff: check for missing env vars or secrets

### 2. Database Connection Failures

**Symptoms**: Health check shows `postgres: degraded`

**Steps**:
1. Verify PostgreSQL is running: `kubectl get pods -n korenet -l app=postgres`
2. Check connection string in secrets: `kubectl get secret essl-secrets -n korenet -o yaml`
3. Test connectivity: `kubectl exec -it <api-pod> -- python -c "from essl_common.database import check_db_health; import asyncio; print(asyncio.run(check_db_health()))"`
4. For Azure PostgreSQL: check firewall rules and VNet connectivity

### 3. Neo4j Connection Issues

**Symptoms**: Graph queries fail, health check shows `neo4j: degraded`

**Steps**:
1. Check Neo4j pod: `kubectl get pods -n korenet -l app=neo4j`
2. Check PVC: `kubectl get pvc -n korenet`
3. Check Neo4j logs: `kubectl logs -n korenet -l app=neo4j --tail=100`
4. Verify Bolt port (7687) connectivity

### 4. Simulation Timeouts

**Symptoms**: Runs stuck in "running" status

**Steps**:
1. Check simulation worker pods
2. Check Redis for job status: `redis-cli GET run_status:<run_id>`
3. Check Celery worker logs
4. If worker is OOMKilled: reduce Monte Carlo iterations or increase memory

### 5. Kafka/Event Hub Issues

**Symptoms**: Signals not being processed, ingestion service degraded

**Steps**:
1. Check Redpanda/Kafka pods
2. Verify topic exists: `rpk topic list`
3. Check consumer lag
4. For Azure Event Hubs: check connection string and namespace quota

## Rollback Procedures

### Application Rollback
```bash
helm history essl -n korenet
helm rollback essl <previous-revision> -n korenet
```

### Database Rollback
```bash
# Check current migration
kubectl exec -it <api-pod> -n korenet -- alembic current

# Downgrade one step
kubectl exec -it <api-pod> -n korenet -- alembic downgrade -1
```

## Data Recovery

### PostgreSQL Backup
```bash
# Azure PostgreSQL has automated backups (35 day retention)
# Point-in-time restore via Azure Portal or CLI
az postgres flexible-server restore --source-server essl-pg --restore-time "2024-01-01T00:00:00Z"
```

### Neo4j Backup
```bash
# From within the Neo4j pod
neo4j-admin database dump neo4j --to-path=/backup/
```

## Escalation

1. **L1**: Check runbooks, restart pods, verify health
2. **L2**: Check logs, investigate root cause, apply fixes
3. **L3**: Infrastructure team for Azure/networking issues
