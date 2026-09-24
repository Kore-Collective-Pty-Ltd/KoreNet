
**Deployment Date**: 2025-10-21 22:03:14 UTC
**Environment**: production
**Namespace**: korenet-prod
**Version**: 7.7.7


- Operations CLI Pod: `korenet-operations-cli`
- ServiceAccount: `korenet-operations`
- ConfigMap: `korenet-operations-scripts`

- ServiceMonitor: `korenet-operations`
- PodMonitor: `korenet-operations`

- ULL Sync Job Template
- Escrow Webhook Service: `korenet-escrow-webhook`



```bash
kubectl exec -it korenet-operations-cli -n korenet-prod -- /bin/bash

cd /opt/korenet/scripts
python3 korectl.py --help

python3 korectl.py status --koreid KORE-TXN-001

python3 korectl.py resubmit \
  --file /workspace/settlement.json \
  --koreids KORE-TXN-001,KORE-TXN-002 \
  --mode prod-dryrun \
  --idempotency-key test-1761084194
```


```bash
kubectl cp settlement.json korenet-prod/korenet-operations-cli:/workspace/

kubectl exec korenet-operations-cli -n korenet-prod -- \
  /opt/korenet/scripts/kore_push_all.sh /workspace/settlement.json

kubectl logs korenet-operations-cli -n korenet-prod -f
```


Required environment variables are configured via Kubernetes secrets:
- `KORENET_PROD_TOKEN`: JWT authentication token
- `KORE_LICK_HMAC_KEY`: LICK HMAC authentication key


View metrics:
```bash
kubectl port-forward -n korenet-prod pod/korenet-operations-cli 9090:9090
```


```bash
kubectl get pods -n korenet-prod -l app=korenet-operations
kubectl describe pod korenet-operations-cli -n korenet-prod
```

```bash
kubectl logs -n korenet-prod korenet-operations-cli --tail=100 -f
```

```bash
kubectl exec korenet-operations-cli -n korenet-prod -- \
  curl -s https://api.korenet.cloud/health
```


1. Configure secrets in `korenet-secrets`
2. Upload settlement files to `/workspace`
3. Run validation tests with dry-run mode
4. Execute production settlements
5. Monitor via Prometheus/Grafana


For issues or questions:
- Check logs: `kubectl logs -n korenet-prod korenet-operations-cli`
- Review documentation: `/opt/korenet/scripts/README.md`
- Contact: bryan@korechain.cloud
