# KoreNet LICK Authentication & gRPC Troubleshooting Guide

## Overview
This guide addresses common issues with LICK authentication (401 errors) and gRPC Fabric connectivity problems in the KoreNet infrastructure.

---

## LICK Authentication Issues (401 Errors)

### Root Causes

#### 1. Incorrect Signature String Format
**Problem**: The LICK signature base string must follow the exact canonical format.

**Solution**: Verify the signature is generated using:
```
canonical_string = body_as_compact_json + '\n' + timestamp
signature = HMAC-SHA256(canonical_string, KORE_LICK_HMAC_KEY)
```

**Implementation Details**:
- Body must be compact JSON (no extra whitespace): `json.dumps(body, separators=(',', ':'))`
- Timestamp must be Unix epoch in seconds
- Signature must be hex-encoded (lowercase)
- Required headers:
  - `x-lick-ts`: Unix timestamp (seconds)
  - `x-lick-sig`: HMAC-SHA256 signature (hex, lowercase)
  - `x-sentinel-trace`: UUID4 for tracing
  - `Content-Type`: application/json

**Code Reference**: `Common.Fabric/Security/LickSigner.cs:21-27`

#### 2. Timestamp Validation Failures
**Problem**: Server rejects requests with timestamps outside the allowed skew window.

**Solution**: 
- Default timestamp skew: ±120 seconds (2 minutes)
- Ensure system clock is synchronized using NTP
- Configuration: `appsettings.json` → `LICK.TimestampSkewSeconds`

**Verification**:
```bash
# Check system time synchronization
timedatectl status

# Sync time if needed
sudo ntpdate -s time.nist.gov
```

**Code Reference**: `Common.Fabric/Security/LickSigner.cs:31-32`

#### 3. Universal LICK Mode Incompatibility
**Problem**: "universal lick" mode may not be supported by the server.

**Solution**: Disable universal mode in configuration:
```json
{
  "LICK": {
    "UniversalMode": false
  }
}
```

**Configuration File**: `KoreNet.API/appsettings.json:61`

#### 4. Missing or Incorrect HMAC Secret
**Problem**: HMAC secret key mismatch between client and server.

**Solution**: Retrieve the correct secret from Azure Key Vault:
```bash
# Using Azure CLI
az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query value -o tsv

# Using environment variable
echo $KORE_LICK_HMAC_KEY
```

**Storage Locations**:
- Azure Key Vault: `koreconfigsa/KORE-LICK-HMAC-KEY`
- Devin Secrets: `KORE_LICK_HMAC_KEY`
- Configuration: `appsettings.json` → `LICK.HmacKey`

---

## gRPC Fabric Connectivity Issues

### Root Causes

#### 1. Network Firewall or Policy Blocking
**Problem**: Outbound traffic to `fabric.korenet.cloud:443` is blocked.

**Solution**: Check and configure network policies:

**For Kubernetes Pods**:
```bash
# Check egress rules
kubectl get networkpolicies -n korenet

# Allow egress to Fabric service
kubectl apply -f - <<EOF
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-fabric-egress
  namespace: korenet
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: fabric-data
    ports:
    - protocol: TCP
      port: 50051
    - protocol: TCP
      port: 443
EOF
```

**For Corporate Firewall**:
- Contact infrastructure team to whitelist:
  - Internal: `fabric-data.default.svc.cluster.local:5001`
  - External: `fabric.korenet.cloud:443`

#### 2. gRPC Connection Timeout Too Short
**Problem**: Client-side connection timeout expires before handshake completes.

**Solution**: Configure proper timeouts in gRPC channel options:

**Updated Configuration** (already applied):
```csharp
var httpHandler = new SocketsHttpHandler
{
    PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5),
    KeepAlivePingDelay = TimeSpan.FromSeconds(30),
    KeepAlivePingTimeout = TimeSpan.FromSeconds(10),
    EnableMultipleHttp2Connections = true,
    ConnectTimeout = TimeSpan.FromSeconds(10)  // 10-second connection timeout
};

var channel = GrpcChannel.ForAddress(address, new GrpcChannelOptions
{
    HttpHandler = httpHandler,
    MaxReceiveMessageSize = 50 * 1024 * 1024,  // 50MB
    MaxSendMessageSize = 50 * 1024 * 1024,     // 50MB
    ThrowOperationCanceledOnCancellation = true
});
```

**Code References**:
- `Common.Fabric/Clients/FabricGrpcClient.cs:17-32`
- `KoreNet.API/Program.cs:616-632`

#### 3. HTTP/2 Protocol Negotiation Failures
**Problem**: Server expects HTTP/2 but client downgrades to HTTP/1.1.

**Solution**: Enforce HTTP/2 on both client and server:

**Server Configuration** (Fabric.Data):
```csharp
builder.Services.Configure<KestrelServerOptions>(options =>
{
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http2;
    });
    
    options.ListenAnyIP(443, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http2;
    });
});
```

**Code Reference**: `Fabric.Data/Program.cs:24-40`

**NGINX Ingress Configuration**:
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: fabric-grpc
  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
    nginx.ingress.kubernetes.io/enable-http2: "true"
spec:
  rules:
  - host: fabric.korenet.cloud
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: fabric-data
            port:
              number: 50051
```

---

## Debugging Tools

### Container Images with Debugging Tools
Both `KoreNet.API` and `Fabric.Data` Docker images now include:
- `curl`: HTTP/HTTPS testing
- `wget`: File downloads and HTTP testing
- `netcat-openbsd`: TCP/UDP connectivity testing
- `dnsutils`: DNS resolution testing (dig, nslookup)
- `iputils-ping`: Network reachability testing
- `grpcurl`: gRPC service testing

### Using grpcurl for gRPC Testing

**List available services**:
```bash
kubectl exec -it <pod-name> -n korenet -- grpcurl -plaintext fabric-data.default.svc.cluster.local:5001 list
```

**Test Fabric.Data service**:
```bash
# Health check
kubectl exec -it <pod-name> -n korenet -- grpcurl -plaintext fabric-data.default.svc.cluster.local:5001 grpc.health.v1.Health/Check

# List methods
kubectl exec -it <pod-name> -n korenet -- grpcurl -plaintext fabric-data.default.svc.cluster.local:5001 list fabric.data.v1.FabricData
```

**Test with LICK authentication**:
```bash
# Generate timestamp and signature
TIMESTAMP=$(date +%s)
BODY='{"vaultId":"test-vault-123"}'
SIGNATURE=$(echo -n "${BODY}\n${TIMESTAMP}" | openssl dgst -sha256 -hmac "$KORE_LICK_HMAC_KEY" | cut -d' ' -f2)

# Make authenticated request
kubectl exec -it <pod-name> -n korenet -- grpcurl \
  -H "x-lick-ts: $TIMESTAMP" \
  -H "x-lick-sig: $SIGNATURE" \
  -H "x-sentinel-trace: $(uuidgen)" \
  -d "$BODY" \
  fabric-data.default.svc.cluster.local:5001 \
  fabric.data.v1.FabricData/GetVault
```

### Network Connectivity Testing

**Test DNS resolution**:
```bash
kubectl exec -it <pod-name> -n korenet -- nslookup fabric-data.default.svc.cluster.local
kubectl exec -it <pod-name> -n korenet -- dig fabric.korenet.cloud
```

**Test TCP connectivity**:
```bash
# Internal service
kubectl exec -it <pod-name> -n korenet -- nc -zv fabric-data.default.svc.cluster.local 5001

# External endpoint
kubectl exec -it <pod-name> -n korenet -- nc -zv fabric.korenet.cloud 443
```

**Test HTTP/2 support**:
```bash
kubectl exec -it <pod-name> -n korenet -- curl -v --http2 https://fabric.korenet.cloud/health
```

---

## Configuration Checklist

### LICK Authentication
- [ ] HMAC secret key matches between client and server
- [ ] Timestamp skew configured (default: 120 seconds)
- [ ] Universal mode disabled (`UniversalMode: false`)
- [ ] Signature format: `HMAC-SHA256(body + '\n' + timestamp)`
- [ ] Headers included: `x-lick-ts`, `x-lick-sig`, `x-sentinel-trace`
- [ ] System clock synchronized via NTP

### gRPC Connectivity
- [ ] Connection timeout configured (10 seconds recommended)
- [ ] HTTP/2 enforced on both client and server
- [ ] Keepalive settings configured (30s ping delay, 10s timeout)
- [ ] Message size limits set (50MB recommended)
- [ ] Network policies allow egress to Fabric service
- [ ] Firewall rules permit traffic to port 443/50051
- [ ] DNS resolution working for `fabric.korenet.cloud`
- [ ] NGINX ingress configured with `backend-protocol: GRPC`

### Container Images
- [ ] Debugging tools installed (curl, wget, grpcurl)
- [ ] Images built with .NET 9 runtime
- [ ] Images tagged with version 7.7.7
- [ ] Images pushed to `korenetsacr.azurecr.io`

---

## Quick Diagnostic Commands

```bash
# Check pod status
kubectl get pods -n korenet | grep -E 'fabric-data|korenet-api'

# View pod logs
kubectl logs -n korenet <pod-name> --tail=100 -f

# Check service endpoints
kubectl get endpoints -n korenet fabric-data

# Test internal connectivity
kubectl run -it --rm debug --image=korenetsacr.azurecr.io/korenet/api:7.7.7 --restart=Never -n korenet -- bash
# Inside pod:
curl -v http://fabric-data.default.svc.cluster.local:5001/health
grpcurl -plaintext fabric-data.default.svc.cluster.local:5001 list

# Check network policies
kubectl get networkpolicies -n korenet
kubectl describe networkpolicy <policy-name> -n korenet

# Verify LICK secret
kubectl get secret -n korenet | grep lick
kubectl get secret <secret-name> -n korenet -o jsonpath='{.data.KORE_LICK_HMAC_KEY}' | base64 -d
```

---

## Common Error Messages and Solutions

### "401 Unauthorized - signature key not found"
- **Cause**: HMAC secret mismatch or missing LICK headers
- **Solution**: Verify HMAC key in Azure Key Vault matches configuration
- **Check**: Ensure all three headers present: `x-lick-ts`, `x-lick-sig`, `x-sentinel-trace`

### "Connection timeout after 5000ms"
- **Cause**: Default timeout too short for network conditions
- **Solution**: Increase `ConnectTimeout` to 10 seconds (already applied)
- **Check**: Network latency between pods using `kubectl exec ... -- ping`

### "HTTP/2 stream 1 was not closed cleanly"
- **Cause**: HTTP/2 protocol negotiation failure
- **Solution**: Verify server enforces HTTP/2 (already applied)
- **Check**: NGINX ingress has `backend-protocol: GRPC` annotation

### "Name resolution failure for fabric.korenet.cloud"
- **Cause**: DNS configuration issue
- **Solution**: Use internal service name `fabric-data.default.svc.cluster.local:5001`
- **Check**: DNS resolution with `kubectl exec ... -- nslookup`

---

## References

- LICK Signer Implementation: `Common.Fabric/Security/LickSigner.cs`
- LICK Interceptor: `Common.Fabric/Security/LickSigningInterceptor.cs`
- gRPC Client Configuration: `Common.Fabric/Clients/FabricGrpcClient.cs`
- Fabric.Data Server: `Fabric.Data/Program.cs`
- API Configuration: `KoreNet.API/appsettings.json`
- API gRPC Setup: `KoreNet.API/Program.cs`

---

## Support

For additional assistance:
- Check Azure Key Vault: `koreconfigsa` for secrets
- Review pod logs: `kubectl logs -n korenet <pod-name>`
- Contact infrastructure team for firewall/network policy changes
- Verify AKS cluster health: `kubectl get nodes`
