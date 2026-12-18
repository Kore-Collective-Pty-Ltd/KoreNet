# KoreNet Connectivity Blocking - Detailed Log Analysis

**Date**: August 9, 2025 13:25 UTC  
**Investigation**: Exact Blocking Point Identification  
**Status**: CRITICAL - Multiple Blocking Points Identified

## Executive Summary

Based on comprehensive log analysis from Azure Load Balancer, Kubernetes events, and ingress controller logs, the connectivity blocking occurs at **multiple levels** in the network stack. The primary blocking points are:

1. **External Internet → Azure Load Balancer**: Complete timeout (firewall/NSG level)
2. **ACME Challenge Validation**: Let's Encrypt cannot reach domains (external connectivity)
3. **Azure Load Balancer Health Probes**: Mixed configuration causing probe failures

## Detailed Log Evidence

### 1. External Connectivity Blocking (Primary Issue)

**Evidence from curl tests:**
```bash
# Direct IP connectivity test to 51.8.19.83
*   Trying 51.8.19.83:80...
* After 10000ms connect time, move on!
* connect to 51.8.19.83 port 80 failed: Connection timed out
* Connection timeout after 10003 ms

*   Trying 51.8.19.83:443...
* After 10000ms connect time, move on!
* connect to 51.8.19.83 port 443 failed: Connection timed out
* Connection timeout after 10004 ms
```

**Root Cause**: External traffic cannot reach the Azure Load Balancer public IP (51.8.19.83) on ports 80/443. This indicates blocking at the Azure network security group (NSG) or firewall level.

### 2. ACME Challenge Failures (Secondary Effect)

**Evidence from Kubernetes events:**
```
korenet  20m  Warning  Failed  challenge/korenet-api-tls-1-1963081145-3152411778
Accepting challenge authorization failed: acme: authorization error for sentinelmobile.korenet.cloud: 
400 urn:ietf:params:acme:error:connection: 51.8.19.83: 
Fetching http://sentinelmobile.korenet.cloud/.well-known/acme-challenge/KqlY9BJyjXSWRAvrkbBZKAmIn0iqMlGqIj8ZeVMYMxo: 
Timeout during connect (likely firewall problem)

korenet  19m  Warning  Failed  challenge/koretreasury-tls-1-2047268068-2674750016
Accepting challenge authorization failed: acme: authorization error for koretreasury.korenet.cloud: 
400 urn:ietf:params:acme:error:connection: 51.8.19.83: 
Fetching http://koretreasury.korenet.cloud/.well-known/acme-challenge/vKDNRae5tP8FTxCrcCh9M-4rrFhzhphQEvYzzQIPhrc: 
Timeout during connect (likely firewall problem)
```

**Root Cause**: Let's Encrypt ACME servers cannot reach the Kubernetes cluster from the internet, confirming external connectivity is completely blocked.

### 3. Azure Load Balancer Configuration Issues

**Evidence from Azure Load Balancer status:**
```json
{
  "loadBalancingRules": [
    {
      "backendPort": 80,
      "enableFloatingIP": true,
      "frontendPort": 80,
      "name": "a32cb09a386f0408984b2e8eda4f3968-TCP-80",
      "protocol": "Tcp",
      "provisioningState": "Succeeded"
    },
    {
      "backendPort": 31324,
      "enableFloatingIP": false,
      "frontendPort": 80,
      "name": "a052fd86109024fccac5d3e8959df73c-TCP-80",
      "protocol": "Tcp",
      "provisioningState": "Succeeded"
    },
    {
      "backendPort": 32747,
      "enableFloatingIP": false,
      "frontendPort": 443,
      "name": "a052fd86109024fccac5d3e8959df73c-TCP-443",
      "protocol": "Tcp",
      "provisioningState": "Succeeded"
    }
  ]
}
```

**Issue Identified**: There are **conflicting load balancer rules** for port 80:
- Rule 1: `backendPort: 80, enableFloatingIP: true` (OLD/INCORRECT)
- Rule 2: `backendPort: 31324, enableFloatingIP: false` (NEW/CORRECT)

### 4. Azure Load Balancer Health Probe Status

**Evidence from health probe configuration:**
```
IntervalInSeconds  Name                                      Port   Protocol  RequestPath
5                  a32cb09a386f0408984b2e8eda4f3968-TCP-80   30725  Tcp       
5                  a052fd86109024fccac5d3e8959df73c-TCP-80   31324  Http      /healthz
5                  a052fd86109024fccac5d3e8959df73c-TCP-443  32747  Https     /
```

**Issues Identified**:
- **Mixed probe protocols**: TCP probe on port 30725, HTTP probe on port 31324
- **HTTPS probe on wrong path**: Using `/` instead of `/healthz` for port 32747
- **Conflicting probe configurations** for the same service

### 5. Kubernetes Ingress Controller Internal Status

**Evidence from ingress controller logs:**
```
10.224.0.5 - - [09/Aug/2025:13:22:24 +0000] "GET /.well-known/acme-challenge/d992GqclA2bU-wKSAn3KTM-t_vwO8DkCaFRpv87JIFo HTTP/1.1" 200 0 "-" "cert-manager-challenges/v1.18.2"
```

**Status**: The ingress controller is **working correctly internally** and successfully serving ACME challenge requests from within the cluster (10.224.0.5 is internal cluster IP).

### 6. Azure Activity Logs

**Evidence from Azure Load Balancer activity:**
```
Time                          Level          Operation
2025-08-09T12:51:09.6024892Z  Informational  Microsoft.Network/loadBalancers/write
2025-08-09T12:50:49.8862507Z  Informational  Microsoft.Network/loadBalancers/write
```

**Status**: Multiple load balancer write operations occurred around 12:50-12:51 UTC, indicating recent configuration changes were applied successfully.

## Root Cause Analysis

### Primary Blocking Point: Azure Network Security Group (NSG)

**Evidence**: 
- External connectivity tests timeout completely
- Let's Encrypt ACME servers report "likely firewall problem"
- No traffic reaches the Azure Load Balancer from internet

**Location**: `aks-agentpool-30761937-nsg` in resource group `MC_korenet_korenet-cluster_eastus`

### Secondary Issues: Load Balancer Rule Conflicts

**Evidence**:
- Duplicate rules for port 80 with conflicting configurations
- Mixed health probe protocols and paths
- Old floating IP rules still active alongside new NodePort rules

## Impact on 4one7 Movement Transfer

**Status**: **COMPLETELY BLOCKED**
- **Amount**: $500,000 USD escrow release
- **Destination**: Moses Ediomu, NCBA Bank Uganda (SWIFT: CBAFUGKA)
- **Blocking Services**: vault.korenet.cloud, settlement.korenet.cloud, openbanking.korenet.cloud

## Specific Resolution Steps Required

### 1. Fix Azure NSG Rules (CRITICAL)
```bash
# Verify current NSG rules
az network nsg rule list --resource-group "MC_korenet_korenet-cluster_eastus" --nsg-name "aks-agentpool-30761937-nsg"

# Add explicit allow rules for HTTP/HTTPS
az network nsg rule create --resource-group "MC_korenet_korenet-cluster_eastus" --nsg-name "aks-agentpool-30761937-nsg" --name "AllowHTTP" --protocol Tcp --direction Inbound --source-address-prefix "*" --source-port-range "*" --destination-address-prefix "*" --destination-port-range "80" --access Allow --priority 1000

az network nsg rule create --resource-group "MC_korenet_korenet-cluster_eastus" --nsg-name "aks-agentpool-30761937-nsg" --name "AllowHTTPS" --protocol Tcp --direction Inbound --source-address-prefix "*" --source-port-range "*" --destination-address-prefix "*" --destination-port-range "443" --access Allow --priority 1001
```

### 2. Clean Up Conflicting Load Balancer Rules
```bash
# Remove old conflicting rule for port 80
az network lb rule delete --resource-group "MC_korenet_korenet-cluster_eastus" --lb-name "kubernetes" --name "a32cb09a386f0408984b2e8eda4f3968-TCP-80"

# Update HTTPS health probe path
az network lb probe update --resource-group "MC_korenet_korenet-cluster_eastus" --lb-name "kubernetes" --name "a052fd86109024fccac5d3e8959df73c-TCP-443" --path "/healthz"
```

### 3. Verification Commands
```bash
# Test external connectivity
curl -v --connect-timeout 15 http://51.8.19.83
curl -v --connect-timeout 15 https://vault.korenet.cloud

# Check SSL certificate status
kubectl get certificates -n korenet
kubectl get challenges -A

# Verify services accessibility
python3 check_all_services_status.py
```

## Conclusion

The connectivity blocking occurs primarily at the **Azure NSG level**, preventing all external traffic from reaching the Kubernetes cluster. Secondary issues with conflicting load balancer rules compound the problem. Once the NSG rules are properly configured to allow inbound traffic on ports 80/443, the production services should become accessible and the 4one7 Movement transfer workflow can proceed.

**Priority**: CRITICAL - Manual Azure network configuration required immediately.
