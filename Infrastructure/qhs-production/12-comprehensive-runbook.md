# QHS Production Runbook
## Quantum Financial System v6.0-GLOBAL Operations Guide

### Table of Contents
1. [Go-Live Procedures](#go-live-procedures)
2. [Rollback Procedures](#rollback-procedures)
3. [Disaster Recovery](#disaster-recovery)
4. [Compliance Attestation](#compliance-attestation)
5. [Monitoring & Alerting](#monitoring--alerting)
6. [Troubleshooting](#troubleshooting)
7. [Emergency Contacts](#emergency-contacts)

---

## Go-Live Procedures

### Pre-Go-Live Checklist (T-24 Hours)

#### 1. Infrastructure Validation
```bash
# Verify cluster health
kubectl get nodes
kubectl get pods -n qhs --field-selector=status.phase!=Running

# Check resource availability
kubectl top nodes
kubectl describe nodes | grep -A 5 "Allocated resources"

# Validate storage
kubectl get pv,pvc -n qhs
```

#### 2. Security Validation
```bash
# Verify secrets exist and are current
kubectl get secrets -n qhs
kubectl describe secret qhs-secrets -n qhs
kubectl describe secret qhs-sovereign-certs -n qhs

# Check certificate expiry
openssl x509 -in /path/to/cert.pem -noout -dates

# Validate HSM connectivity
curl -k https://hsm.korenet.tech:12345/health
```

#### 3. Network & DNS Validation
```bash
# Test DNS resolution
dig api.qhs.korenet.tech
dig freedom.qhs.korenet.tech
dig qhs.korenet.tech

# Verify ingress controller
kubectl get ingress -n qhs
kubectl describe ingress qhs-ingress -n qhs

# Test external connectivity
curl -k https://api.qhs.korenet.tech/health
```

### Go-Live Execution (T-0)

#### Phase 1: Core Services Deployment (0-15 minutes)
```bash
# 1. Create namespace and apply ConfigMap
kubectl create namespace qhs --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f 1-qhs-configmap.yaml

# 2. Apply secrets (ensure these are prepared beforehand)
kubectl apply -f qhs-secrets.yaml
kubectl apply -f qhs-sovereign-certs.yaml

# 3. Deploy core services
kubectl apply -f 2-qhs-api-deployment.yaml
kubectl apply -f 3-qpm-deployment.yaml

# 4. Wait for deployments to be ready
kubectl rollout status deployment/qhs-api -n qhs --timeout=300s
kubectl rollout status deployment/qpm -n qhs --timeout=300s
```

#### Phase 2: Network & Scaling (15-30 minutes)
```bash
# 5. Apply ingress and networking
kubectl apply -f 4-qhs-ingress.yaml

# 6. Apply autoscaling
kubectl apply -f 5-qhs-hpa.yaml

# 7. Verify ingress is receiving traffic
kubectl get ingress -n qhs
sleep 60  # Wait for load balancer propagation
```

#### Phase 3: Validation & Monitoring (30-45 minutes)
```bash
# 8. Run smoke tests
./10-smoke-tests.sh

# 9. Verify monitoring
kubectl apply -f 8-prometheus-alerts.yaml

# 10. Check all services are healthy
kubectl get pods,svc,ingress -n qhs
```

### Post-Go-Live Validation (T+1 Hour)

#### Functional Testing
```bash
# Test QPM transfer functionality
curl -k -X POST https://api.qhs.korenet.tech/qpm/v3/transfer \
  -H "Content-Type: application/quantum-json" \
  -H "X-KoreID: QID-INST-QPM-ACCESS" \
  -d '{
    "transaction": {
      "from": "KoreVault_Master_USA_001",
      "to": "Common_Pool_EUR_SKR",
      "amount": "1000000 SKR",
      "compliance": {
        "auto_file_ucc": true,
        "sovereign_approval": "ECB_QSEAL_VERIFIED"
      }
    }
  }'

# Test E2E infrastructure
curl -k -X POST https://freedom.qhs.korenet.tech/e2e/v1/begin \
  -H "Content-Type: application/quantum-freedom" \
  -d '{
    "entry": {
      "user": "QID-USER-GOLIVE-TEST",
      "assets": {"gold": "100 SKR"}
    },
    "destination": {
      "type": "Sovereign_Nostro",
      "jurisdiction": "EU_MiCA_Zone"
    }
  }'
```

#### Performance Validation
```bash
# Check quantum lock latency
for i in {1..10}; do
  start=$(date +%s%N)
  curl -k -s https://api.qhs.korenet.tech/qpm/v3/quantum-lock/test \
    -X POST -d '{"test": true}' > /dev/null
  end=$(date +%s%N)
  latency=$(( (end - start) / 1000 ))
  echo "Latency: ${latency}μs"
done
```

---

## Rollback Procedures

### Emergency Rollback (< 5 minutes)

#### Immediate Service Rollback
```bash
# 1. Rollback to previous deployment
kubectl rollout undo deployment/qhs-api -n qhs
kubectl rollout undo deployment/qpm -n qhs

# 2. Wait for rollback completion
kubectl rollout status deployment/qhs-api -n qhs --timeout=180s
kubectl rollout status deployment/qpm -n qhs --timeout=180s

# 3. Verify services are healthy
kubectl get pods -n qhs
./10-smoke-tests.sh
```

#### DNS Rollback (if required)
```bash
# Revert DNS changes using Terraform
cd terraform/
terraform plan -var="kubernetes_external_ip=OLD_IP_ADDRESS"
terraform apply -var="kubernetes_external_ip=OLD_IP_ADDRESS" -auto-approve

# Or manual DNS update
# Update DNS records to point to previous infrastructure
```

### Planned Rollback (15-30 minutes)

#### Data Backup Before Rollback
```bash
# 1. Backup current configuration
kubectl get configmap qhs-config -n qhs -o yaml > qhs-config-backup-$(date +%Y%m%d-%H%M%S).yaml

# 2. Export current secrets (encrypted)
kubectl get secrets -n qhs -o yaml > qhs-secrets-backup-$(date +%Y%m%d-%H%M%S).yaml

# 3. Backup persistent data (if any)
kubectl exec -n qhs deployment/qhs-api -- tar czf - /var/log/qhs > qhs-logs-backup-$(date +%Y%m%d-%H%M%S).tar.gz
```

#### Controlled Rollback
```bash
# 1. Scale down new deployment gradually
kubectl scale deployment qhs-api --replicas=2 -n qhs
kubectl scale deployment qpm --replicas=2 -n qhs
sleep 30

kubectl scale deployment qhs-api --replicas=1 -n qhs
kubectl scale deployment qpm --replicas=1 -n qhs
sleep 30

# 2. Deploy previous version
kubectl set image deployment/qhs-api qhs-api=registry.korenet.tech/qhs/qhs-api:PREVIOUS_VERSION -n qhs
kubectl set image deployment/qpm qpm=registry.korenet.tech/qhs/qpm:PREVIOUS_VERSION -n qhs

# 3. Scale back up
kubectl scale deployment qhs-api --replicas=3 -n qhs
kubectl scale deployment qpm --replicas=4 -n qhs

# 4. Verify rollback success
kubectl rollout status deployment/qhs-api -n qhs
kubectl rollout status deployment/qpm -n qhs
```

---

## Disaster Recovery

### Multi-Region Failover

#### Primary Region Failure Detection
```bash
# Automated health check script (run every 30 seconds)
#!/bin/bash
PRIMARY_HEALTH=$(curl -s -o /dev/null -w "%{http_code}" https://api.qhs.korenet.tech/health)
if [ "$PRIMARY_HEALTH" != "200" ]; then
  echo "PRIMARY REGION DOWN - INITIATING FAILOVER"
  ./initiate-dr-failover.sh
fi
```

#### DR Failover Procedure
```bash
# 1. Activate secondary region
kubectl config use-context qhs-dr-region

# 2. Verify DR cluster health
kubectl get nodes
kubectl get pods -n qhs

# 3. Update DNS to point to DR region
terraform apply -var="kubernetes_external_ip=DR_REGION_IP" -auto-approve

# 4. Verify DR services
curl -k https://api.qhs.korenet.tech/health

# 5. Notify stakeholders
echo "DR ACTIVATED: QHS services now running from secondary region" | \
  mail -s "QHS DR ACTIVATION" platform@korenet.tech
```

#### Data Synchronization
```bash
# Continuous data replication (should be automated)
# 1. Database replication status
kubectl exec -n qhs postgresql-primary -- psql -c "SELECT * FROM pg_stat_replication;"

# 2. Vault state synchronization
kubectl exec -n qhs deployment/qhs-api -- /app/tools/sync-vault-state.sh --target=dr-region

# 3. HSM key synchronization
# Ensure HSM keys are replicated across regions
```

### Recovery Procedures

#### Primary Region Recovery
```bash
# 1. Verify primary region is healthy
kubectl config use-context qhs-primary-region
kubectl get nodes
kubectl get pods -n qhs

# 2. Sync data from DR to primary
kubectl exec -n qhs deployment/qhs-api -- /app/tools/sync-from-dr.sh

# 3. Gradually shift traffic back
# Update DNS with weighted routing (90% DR, 10% Primary)
terraform apply -var="primary_weight=10" -var="dr_weight=90"

# Monitor for 30 minutes, then shift to 50/50
terraform apply -var="primary_weight=50" -var="dr_weight=50"

# Finally, full cutover back to primary
terraform apply -var="primary_weight=100" -var="dr_weight=0"
```

---

## Compliance Attestation

### Daily Compliance Checks

#### NIST-PQC Validation
```bash
# Verify quantum cryptography compliance
kubectl exec -n qhs deployment/qhs-api -- /app/compliance/nist-pqc-check.sh
# Expected output: "NIST-PQC LEVEL-5 COMPLIANT"
```

#### OFAC/FATF Screening Validation
```bash
# Test screening engine
curl -k -X POST https://api.qhs.korenet.tech/compliance/v1/ofac-screen \
  -H "Content-Type: application/json" \
  -d '{
    "screening_request": {
      "entity_type": "individual",
      "name": "Test Entity",
      "country": "US",
      "transaction_amount": "1000000 USD"
    }
  }'
# Expected: Screening results with compliance status
```

#### UCC Auto-Filing Verification
```bash
# Check UCC filing system
kubectl logs -n qhs deployment/qhs-api | grep "UCC_FILING"
# Verify filings are being submitted to appropriate jurisdictions
```

### Weekly Compliance Reports

#### Generate Compliance Report
```bash
#!/bin/bash
# Weekly compliance attestation script

REPORT_DATE=$(date +%Y-%m-%d)
REPORT_FILE="qhs-compliance-report-${REPORT_DATE}.json"

# Collect compliance metrics
kubectl exec -n qhs deployment/qhs-api -- /app/compliance/generate-report.sh > $REPORT_FILE

# Validate report contents
jq '.nist_pqc_compliance == "LEVEL-5"' $REPORT_FILE
jq '.ofac_screening_operational == true' $REPORT_FILE
jq '.ucc_filing_operational == true' $REPORT_FILE
jq '.fatf_compliance == true' $REPORT_FILE

# Submit to compliance team
mail -s "QHS Weekly Compliance Report" -a $REPORT_FILE compliance@korenet.tech < /dev/null
```

### Audit Trail Verification
```bash
# Verify immutable audit trail
kubectl exec -n qhs deployment/qhs-api -- /app/audit/verify-blockchain-anchoring.sh

# Check audit log integrity
kubectl exec -n qhs deployment/qhs-api -- /app/audit/verify-merkle-tree.sh

# Generate audit trail report
kubectl exec -n qhs deployment/qhs-api -- /app/audit/generate-audit-report.sh \
  --start-date=$(date -d '7 days ago' +%Y-%m-%d) \
  --end-date=$(date +%Y-%m-%d)
```

---

## Monitoring & Alerting

### Key Metrics to Monitor

#### System Health Metrics
- **Service Availability**: `up{job="qhs-api"}`, `up{job="qpm"}`
- **Response Time**: `histogram_quantile(0.99, http_request_duration_seconds)`
- **Error Rate**: `rate(http_requests_total{status=~"5.."}[5m])`
- **Throughput**: `rate(qpm_transactions_total[1m])`

#### Business Metrics
- **Quantum Lock Latency**: `histogram_quantile(0.99, qpm_quantum_lock_duration_seconds)`
- **Settlement Success Rate**: `rate(qhs_settlement_success_total[5m])`
- **Compliance Failures**: `rate(qhs_compliance_failures_total[5m])`
- **Vault Balance Changes**: `delta(qhs_vault_balance_total[10m])`

### Alert Response Procedures

#### Critical Alerts (Immediate Response)
```bash
# QHS API Down
1. Check pod status: kubectl get pods -n qhs
2. Check logs: kubectl logs -n qhs deployment/qhs-api --tail=100
3. If pod crash loop: kubectl describe pod -n qhs POD_NAME
4. Restart if needed: kubectl rollout restart deployment/qhs-api -n qhs
5. Escalate if not resolved in 5 minutes

# Settlement Failure
1. Check sovereign endpoint connectivity
2. Verify HSM connectivity
3. Check compliance engine status
4. Review transaction logs
5. Notify finance team immediately
```

#### Warning Alerts (Response within 15 minutes)
```bash
# High Latency
1. Check system resources: kubectl top pods -n qhs
2. Review HPA status: kubectl get hpa -n qhs
3. Check for resource constraints
4. Scale manually if needed: kubectl scale deployment qhs-api --replicas=6 -n qhs

# Certificate Expiry Warning
1. Check certificate details: openssl x509 -in cert.pem -noout -dates
2. Initiate certificate renewal process
3. Schedule maintenance window for certificate update
```

---

## Troubleshooting

### Common Issues

#### 1. Pod Startup Failures
```bash
# Diagnosis
kubectl describe pod -n qhs POD_NAME
kubectl logs -n qhs POD_NAME --previous

# Common causes and solutions:
# - Missing secrets: kubectl get secrets -n qhs
# - Resource constraints: kubectl describe nodes
# - Image pull issues: kubectl describe pod POD_NAME | grep -A 5 "Events"
```

#### 2. Ingress/Connectivity Issues
```bash
# Diagnosis
kubectl get ingress -n qhs
kubectl describe ingress qhs-ingress -n qhs
kubectl get endpoints -n qhs

# Test internal connectivity
kubectl run test-pod --image=curlimages/curl -it --rm -- sh
# From inside pod: curl http://qhs-api.qhs.svc.cluster.local/health
```

#### 3. Performance Issues
```bash
# Check resource utilization
kubectl top pods -n qhs
kubectl top nodes

# Check HPA status
kubectl get hpa -n qhs
kubectl describe hpa qhs-api-hpa -n qhs

# Review metrics
curl -k https://api.qhs.korenet.tech/metrics | grep qhs_
```

#### 4. Compliance Engine Failures
```bash
# Check compliance service logs
kubectl logs -n qhs deployment/qhs-api | grep -i compliance

# Test individual compliance components
curl -k -X POST https://api.qhs.korenet.tech/compliance/v1/health

# Verify external compliance endpoints
curl -k https://ecb-qseal.europa.eu/qhs/health
```

### Performance Tuning

#### JVM Tuning (if applicable)
```yaml
env:
- name: JAVA_OPTS
  value: "-Xmx2g -Xms1g -XX:+UseG1GC -XX:MaxGCPauseMillis=50"
```

#### Database Connection Tuning
```yaml
env:
- name: DB_POOL_SIZE
  value: "20"
- name: DB_CONNECTION_TIMEOUT
  value: "30000"
```

---

## Emergency Contacts

### Escalation Matrix

#### Level 1 - Platform Team (0-15 minutes)
- **Primary**: platform@korenet.tech
- **Phone**: +1-555-PLATFORM
- **Teams**: #qhs-platform-alerts

#### Level 2 - Engineering Leadership (15-30 minutes)
- **CTO**: cto@korenet.tech
- **Engineering Manager**: engineering@korenet.tech
- **Phone**: +1-555-ENGINEER

#### Level 3 - Executive Team (30+ minutes)
- **CEO**: ceo@korenet.tech
- **COO**: coo@korenet.tech
- **Phone**: +1-555-EXECUTIVE

### Specialized Teams

#### Security Team
- **Email**: security@korenet.tech
- **Phone**: +1-555-SECURITY
- **Teams**: #qhs-security-incidents

#### Compliance Team
- **Email**: compliance@korenet.tech
- **Phone**: +1-555-COMPLIANCE
- **Teams**: #qhs-compliance

#### Finance Team (Settlement Issues)
- **Email**: finance@korenet.tech
- **Phone**: +1-555-FINANCE
- **Teams**: #qhs-finance

### External Contacts

#### Sovereign Banking Partners
- **ECB Emergency**: +49-69-1344-0
- **Federal Reserve**: +1-202-452-3000
- **Bank of England**: +44-20-3461-4444

#### Infrastructure Providers
- **Azure Support**: Enterprise Support Portal
- **Cloudflare**: Enterprise Support
- **HSM Provider**: YubiHSM Support Portal

---

## Maintenance Windows

### Scheduled Maintenance
- **Weekly**: Sundays 02:00-04:00 UTC (Low-impact updates)
- **Monthly**: First Sunday 01:00-05:00 UTC (Major updates)
- **Quarterly**: Security patches and compliance updates

### Emergency Maintenance
- **Authorization Required**: CTO + Platform Lead
- **Notification**: 30 minutes advance notice minimum
- **Communication**: All stakeholders via email + Teams

---

*This runbook should be reviewed and updated monthly. Last updated: August 8, 2025*
*Version: 6.0.0*
*Owner: Platform Team*
