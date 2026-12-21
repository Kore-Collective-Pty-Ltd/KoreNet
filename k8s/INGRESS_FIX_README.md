# KoreNet API Ingress Fix

## Issue Summary
- **503 Service Unavailable** - nginx cannot reach backend
- **SSL Certificate** - migrated to Azure Key Vault Premium wildcard certificate (wildcardcloudcert)
- **Service Port Mismatch** - service was targeting wrong container port

## Fixes Applied

### 1. Service Configuration
- **Fixed port mapping**: Service port 80 now correctly targets container port 8080
- Removed incorrect port 8081 references

### 2. Ingress Configuration  
- **Consolidated configuration**: Single, authoritative ingress resource
- **SSL certificate**: Uses Azure Key Vault Premium wildcard certificate (wildcardcloudcert for *.korenet.cloud)
- **Proper nginx annotations**: Timeouts, CORS, rate limiting, health checks
- **Backend protocol**: Set to HTTP (matches deployment)

### 3. Certificate Management
- **Wildcard Certificate**: Azure Key Vault Premium certificate `wildcardcloudcert` for *.korenet.cloud
- **VIP Certificate**: Azure Key Vault Premium certificate `wildcardvipcert` for *.korenet.vip
- **Auto-renewal**: Managed by Azure Key Vault
- **TLS secret**: `wildcardcloudcert` (synced from Azure Key Vault via CSI driver)
- **Note**: `*.korenet.cloud` domains (database-service) still use cert-manager with `database-service-tls`

## Deployment Steps

### Prerequisites
```bash
# Authenticate with Azure and get AKS credentials
az login
az aks get-credentials --resource-group korenet-production --name akskoreneet --overwrite-existing
```

### Step 1: Install/Verify cert-manager
```bash
# Check if cert-manager is installed
kubectl get pods -n cert-manager

# If not installed, install cert-manager
kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.18.2/cert-manager.yaml

# Wait for cert-manager to be ready
kubectl wait --for=condition=Available --timeout=300s deployment/cert-manager -n cert-manager
```

### Step 2: Apply ClusterIssuer
```bash
kubectl apply -f k8s/cert-manager-clusterissuer.yaml

# Verify ClusterIssuer is ready
kubectl get clusterissuer
kubectl describe clusterissuer letsencrypt-prod
```

### Step 3: Delete Old Ingress (if exists)
```bash
# Remove conflicting ingress resources
kubectl delete ingress korenet-api -n korenet --ignore-not-found=true
kubectl delete ingress korenet-korenet-api -n korenet --ignore-not-found=true

# Delete old certificate secrets (optional)
kubectl delete secret korenet-api-tls -n korenet --ignore-not-found=true
kubectl delete secret api-korenet-cloud-tls -n korenet --ignore-not-found=true
# NOTE: database-service-tls is still used for *.korenet.cloud domains — do NOT delete
```

### Step 4: Apply Fixed Configuration
```bash
# Apply new service and ingress
kubectl apply -f k8s/korenet-api-fixed-ingress.yaml

# Verify resources
kubectl get svc korenet-api -n korenet
kubectl get ingress korenet-api -n korenet
```

### Step 5: Monitor Certificate Generation
```bash
# Watch certificate creation
kubectl get certificate -n korenet -w

# Check certificate secret exists
kubectl get secret wildcardcloudcert -n korenet

# Check certificate request
kubectl get certificaterequest -n korenet
kubectl describe certificaterequest -n korenet

# Check cert-manager logs if issues occur
kubectl logs -n cert-manager deployment/cert-manager -f
```

### Step 6: Verify Ingress
```bash
# Check ingress status
kubectl get ingress korenet-api -n korenet
kubectl describe ingress korenet-api -n korenet

# Check nginx ingress controller logs
kubectl logs -n ingress-nginx deployment/ingress-nginx-controller -f
```

### Step 7: Test Endpoints
```bash
# Wait for certificate to be ready (can take 1-2 minutes)
sleep 120

# Test health endpoint
curl -v https://api.korenet.cloud/health/ready

# Test live endpoint  
curl -v https://api.korenet.cloud/health/live

# Test API docs
curl -I https://api.korenet.cloud/docs

# Full SSL verification
curl -v --cacert /etc/ssl/certs/ca-certificates.crt https://api.korenet.cloud/health/ready
```

## Verification Checklist

- [ ] cert-manager is running
- [ ] ClusterIssuer `letsencrypt-prod` is ready
- [ ] Service `korenet-api` exists and targets port 8080
- [ ] Ingress `korenet-api` exists with correct annotations
- [ ] Certificate secret `wildcardcloudcert` exists and is valid
- [ ] HTTPS endpoint returns 200 OK (not 503)
- [ ] SSL certificate is valid and trusted
- [ ] Health endpoints accessible at /health/ready and /health/live

## Troubleshooting

### Certificate Not Generating
```bash
# Check ClusterIssuer
kubectl describe clusterissuer letsencrypt-prod

# Check Challenge
kubectl get challenge -n korenet
kubectl describe challenge -n korenet $(kubectl get challenge -n korenet -o jsonpath='{.items[0].metadata.name}')

# Check cert-manager logs
kubectl logs -n cert-manager deployment/cert-manager --tail=100
```

### Still Getting 503
```bash
# Check pods are running
kubectl get pods -n korenet -l app=korenet-api

# Check service endpoints
kubectl get endpoints korenet-api -n korenet

# Verify pods are ready
kubectl describe pod -n korenet -l app=korenet-api | grep -A 5 "Readiness"

# Test service directly
kubectl run test-pod --rm -i --tty --image=curlimages/curl -- curl http://korenet-api.korenet.svc.cluster.local/health/ready
```

### DNS Issues
```bash
# Verify DNS points to ingress controller IP
nslookup api.korenet.cloud

# Get ingress controller external IP
kubectl get svc -n ingress-nginx ingress-nginx-controller

# Ensure DNS A record points to that IP
```

## Expected Result

After successful deployment:
- ✅ `https://api.korenet.cloud` returns valid response (not 503)
- ✅ SSL certificate is trusted and valid (Azure Key Vault Premium wildcard)
- ✅ Certificate auto-renews via Azure Key Vault
- ✅ All API endpoints accessible
- ✅ Swagger UI available at https://api.korenet.cloud/docs

## Rollback

If issues occur:
```bash
# Revert to previous ingress (if backup exists)
kubectl apply -f k8s/korenet-api-ingress-backup.yaml

# Or delete and manually recreate
kubectl delete -f k8s/korenet-api-fixed-ingress.yaml
```

## Notes

- **Certificate Source**: Azure Key Vault Premium wildcard certificate (wildcardcloudcert)
- **TLS PFX Password**: Empty string when extracting from Azure Key Vault
- **DNS Propagation**: Ensure DNS is properly configured
- **CSI Driver**: Certificates synced to K8s secrets via Azure Key Vault CSI driver

## Contact

For issues or questions, check:
- cert-manager logs: `kubectl logs -n cert-manager deployment/cert-manager`
- ingress-nginx logs: `kubectl logs -n ingress-nginx deployment/ingress-nginx-controller`
- pod logs: `kubectl logs -n korenet deployment/korenet-api`
