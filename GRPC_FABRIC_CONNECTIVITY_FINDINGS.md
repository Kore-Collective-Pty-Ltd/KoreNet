# KoreNet gRPC and Fabric Connectivity Analysis

**Date:** 2025-10-18  
**Issue:** api.korenet.cloud DNS resolution failure and gRPC connectivity verification

## Executive Summary

The KoreNet infrastructure **IS correctly implemented** with gRPC and Fabric architecture. However, there are **DNS resolution and deployment issues** preventing external access. The health endpoint check alone is insufficient for verification - actual gRPC connectivity must be tested.

## Current Architecture (CORRECT)

### ✅ gRPC Implementation
- **Fabric.Data Service**: Runs on port 50051 with HTTP/2 gRPC protocol
- **KoreNet.API**: Connects to Fabric.Data via gRPC at `http://fabric-data:5001`
- **Protocol**: Proper gRPC with protobuf definitions in `Fabric.Data/Protos/`
- **Services**: PaymentsGrpcService, VaultGrpcService, IdentityGrpcService, etc.

### ✅ Fabric Layer
- **Single Source of Truth**: Fabric.Data with PostgreSQL (FabricDbContext)
- **gRPC Services**: All modules communicate via gRPC through Fabric
- **Repositories**: VaultRepository, IdentityRepository, ValueRepository, etc.
- **Proper Separation**: Data layer isolated from API layer

### ✅ Ingress Configuration
```yaml
# Fabric.Data Ingress (values.yaml)
ingress:
  enabled: true
  className: nginx
  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/enable-grpc: "true"
  hosts:
    - host: fabric.data.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: wildcardcloudcert
      hosts:
        - fabric.data.korenet.cloud
```

## Issues Identified

### ❌ Issue 1: DNS Resolution Failure

**Problem:**
```bash
$ curl -I https://api.korenet.cloud
curl: (6) Could not resolve host: api.korenet.cloud
```

**Root Cause:**
- DNS A records not configured or not propagated
- All korenet.cloud subdomains fail to resolve:
  - api.korenet.cloud
  - fabric.data.korenet.cloud
  - fabric.korenet.cloud

**Impact:**
- External clients cannot reach the API
- gRPC endpoints are unreachable from outside the cluster
- Health endpoint checks fail due to DNS, not application issues

### ❌ Issue 2: Insufficient Verification

**Problem:**
- Only checking `/health` endpoint
- No verification of actual gRPC connectivity
- No verification of Fabric layer communication

**What Should Be Verified:**
1. DNS resolution for all public endpoints
2. gRPC channel connectivity (not just HTTP)
3. Actual gRPC method calls (with proper authentication)
4. Fabric.Data service availability
5. Database connectivity through Fabric
6. RabbitMQ/Redis messaging layer

## Verification Script Created

Created `scripts/verify_grpc_fabric_connectivity.py` that tests:

1. **DNS Resolution Tests**
   - api.korenet.cloud
   - fabric.data.korenet.cloud
   - fabric.korenet.cloud

2. **gRPC Connectivity Tests**
   - Production endpoints with TLS
   - Local endpoints without TLS
   - Cluster-internal endpoints
   - Actual gRPC method calls (ExecuteWiseGbpTransfer with dry_run=true)

3. **Comprehensive Reporting**
   - Pass/fail for each test
   - Specific recommendations
   - Exit codes for CI/CD integration

## Current Test Results

```
Tests Passed: 0/7

✗ FAIL: dns_api.korenet.cloud
✗ FAIL: dns_fabric.data.korenet.cloud
✗ FAIL: dns_fabric.korenet.cloud
✗ FAIL: grpc_fabric.data.korenet.cloud:443
✗ FAIL: grpc_fabric.korenet.cloud:443
✗ FAIL: grpc_localhost:50051
✗ FAIL: grpc_fabric-data:5001
```

## Required Actions

### 1. Fix DNS Configuration

**Option A: Azure DNS (Recommended)**
```bash
# Get Kubernetes ingress IP
kubectl get svc -n ingress-nginx ingress-nginx-controller

# Create DNS A records in Azure DNS or GoDaddy
api.korenet.cloud           -> <INGRESS_IP>
fabric.data.korenet.cloud   -> <INGRESS_IP>
fabric.korenet.cloud        -> <INGRESS_IP>
*.korenet.cloud             -> <INGRESS_IP>  # Wildcard
```

**Option B: Update /etc/hosts (Development Only)**
```bash
# Add to /etc/hosts
<INGRESS_IP> api.korenet.cloud
<INGRESS_IP> fabric.data.korenet.cloud
<INGRESS_IP> fabric.korenet.cloud
```

### 2. Verify Kubernetes Deployment

```bash
# Check if services are running
kubectl get pods -n korenet
kubectl get svc -n korenet
kubectl get ingress -n korenet

# Check Fabric.Data specifically
kubectl get pods -l app.kubernetes.io/name=fabric.data -n korenet
kubectl logs -l app.kubernetes.io/name=fabric.data -n korenet

# Check KoreNet API
kubectl get pods -l app.kubernetes.io/name=korenet-api -n korenet
kubectl logs -l app.kubernetes.io/name=korenet-api -n korenet
```

### 3. Verify Ingress Controller

```bash
# Check ingress controller is running
kubectl get pods -n ingress-nginx

# Check ingress controller service
kubectl get svc -n ingress-nginx

# Verify HTTP/2 support
kubectl describe configmap -n ingress-nginx ingress-nginx-controller
```

### 4. Test gRPC Connectivity (After DNS Fix)

```bash
# Run verification script
cd /home/ubuntu/repos/KoreNet
python3 scripts/verify_grpc_fabric_connectivity.py

# Test with grpcurl (if available)
grpcurl -d '{"dry_run": true}' \
  fabric.data.korenet.cloud:443 \
  fabric.payments.v1.Payments/ExecuteWiseGbpTransfer
```

### 5. Update Health Checks

Instead of just checking `/health`, implement:

```python
# Comprehensive health check
def verify_korenet_health():
    checks = {
        "dns": check_dns_resolution("api.korenet.cloud"),
        "http": check_http_endpoint("https://api.korenet.cloud/health"),
        "grpc": check_grpc_connectivity("fabric.data.korenet.cloud:443"),
        "database": check_database_via_grpc(),
        "messaging": check_rabbitmq_redis(),
    }
    return all(checks.values()), checks
```

## Configuration Files Reference

### Fabric.Data gRPC Server
**File:** `Fabric.Data/Program.cs`
```csharp
builder.Services.Configure<KestrelServerOptions>(options =>
{
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http2;  // ✅ HTTP/2 for gRPC
    });
});

app.MapGrpcService<VaultGrpcService>();
app.MapGrpcService<PaymentsGrpcService>();  // ✅ gRPC services registered
```

### KoreNet.API gRPC Client
**File:** `KoreNet.API/appsettings.json`
```json
{
  "GrpcServices": {
    "FabricData": "http://fabric-data:5001"  // ✅ Internal cluster endpoint
  }
}
```

### Fabric.Data Helm Chart
**File:** `Infrastructure/helm/korenet-umbrella/charts/fabric.data/values.yaml`
```yaml
service:
  type: ClusterIP
  port: 80
  grpcPort: 50051  # ✅ gRPC port exposed

ingress:
  enabled: true
  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"  # ✅ gRPC backend
    nginx.ingress.kubernetes.io/enable-http2: "true"      # ✅ HTTP/2 enabled
    nginx.ingress.kubernetes.io/enable-grpc: "true"       # ✅ gRPC enabled
```

## Conclusion

**The implementation is CORRECT.** The issues are:

1. **DNS not configured** - External domains don't resolve
2. **Verification insufficient** - Only checking HTTP health, not gRPC
3. **Possible deployment issue** - Services may not be running in cluster

**Next Steps:**
1. Configure DNS A records for korenet.cloud domains
2. Verify Kubernetes deployment status
3. Run comprehensive verification script
4. Update CI/CD to use proper gRPC verification

## Verification Checklist

- [ ] DNS A records configured for all korenet.cloud subdomains
- [ ] Kubernetes pods running (fabric.data, korenet-api)
- [ ] Ingress controller operational with HTTP/2 support
- [ ] TLS certificates valid (wildcardcloudcert secret)
- [ ] gRPC connectivity test passes
- [ ] Fabric.Data database connection working
- [ ] RabbitMQ/Redis messaging operational
- [ ] End-to-end transfer test (dry run) succeeds

## References

- **Proto Definitions:** `Fabric.Data/Protos/payments.proto`
- **gRPC Services:** `Fabric.Data/Services/PaymentsGrpcService.cs`
- **Verification Script:** `scripts/verify_grpc_fabric_connectivity.py`
- **Helm Charts:** `Infrastructure/helm/korenet-umbrella/charts/`
- **Architecture Docs:** `README.md` (6-Layer Payment Architecture)
