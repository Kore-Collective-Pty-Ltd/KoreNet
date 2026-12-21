# CoreBankingAdapters Runbooks

## Service Health Check
```
GET /health
```

## Troubleshooting
1. Check HealthGate status - all dependencies must be reachable
2. Check toggle service connectivity
3. Check LICK service connectivity
4. Check audit service connectivity
5. Review structured logs in Application Insights

## Emergency Procedures
- Corridor freeze: Use Sentinel to disable corridor via KoreToggles
- Service restart: Kubernetes will re-run HealthGate checks
- Audit gap: Check KoreAudit anchor status and replay if needed
