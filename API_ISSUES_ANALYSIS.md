# KoreNet API Issues Analysis & Mediation

**Date**: 2025-09-30 12:50 UTC  
**Investigation**: Post NSG/LB Rule Fixes

## ✅ Completed Tasks

### 1. Azure NSG Rules
- **Status**: Already configured correctly
- **Rule**: `allow-korenet-external-1754897236` (Priority 1000)
- **Allows**: TCP ports 80/443 from all sources to all destinations
- **Verification**: NSG rules are not the problem

### 2. Load Balancer Rule Cleanup
- **Status**: Successfully completed
- **Removed**: Duplicate rule `a46a1f804d6f94613aa2191efc5040c5-TCP-80`
- **Remaining Rules**: 
  - `a168ec159fb054138a907a14c10f53a4-TCP-80` (HTTP)
  - `a168ec159fb054138a907a14c10f53a4-TCP-443` (HTTPS)
  - `a46a1f804d6f94613aa2191efc5040c5-TCP-443` (HTTPS)

## 🔴 Critical Issues Identified

### 1. Backend API Pod Failures
**Status**: CrashLoopBackOff
```
korenet-api-7dd4d988d7-gnqzl    0/1  CrashLoopBackOff  5 (35s ago)  4m44s
```
**Impact**: API requests return 503 Service Unavailable
**Root Cause**: Application crash or misconfiguration

### 2. Image Pull Failures
**Affected Pods**:
- `korenet-korenet-v13-api`: ImagePullBackOff
- `korenet-rabbitmq-0`: ImagePullBackOff (3h7m)
- `korenet-redis-master-0`: ImagePullBackOff (3h30m)
- `korenet-redis-replicas-0`: ImagePullBackOff (3h30m)
- `v13-api-test`: ImagePullBackOff

**Root Cause**: Container images not found in registry or authentication issues

### 3. SSL Certificate Issues
**korenet.cloud Certificates**:
- `wildcardcloudcert`: False (not ready)
- `korenet-v13-api-tls`: False (not ready)

**korenet.vip Certificates**:
- No certificates found for korenet.vip domain
- Need to create certificate resources

### 4. Network Routing Status
**Load Balancer IPs**:
- `20.242.190.224` (ingress-nginx-controller) ✓ Accessible
- `4.246.237.205` (app-routing-system) ✓ Accessible

**Ingress Status**:
- Ingress controller responding ✓
- Backend services returning 503 ✗

## 📋 Recommended Mediation Steps

### Priority 1: Fix API Pod Crashes
1. Check API pod logs for crash details
2. Verify environment variables and secrets
3. Check database connectivity (PostgreSQL is running)
4. Restart deployment if configuration issue

### Priority 2: Fix Image Pull Issues
1. Verify container registry authentication
2. Check image tags exist in registry
3. Update image pull secrets if needed
4. Consider using available images or rebuilding

### Priority 3: SSL Certificate Configuration
1. Create certificate for *.korenet.vip wildcard
2. Fix wildcardcloudcert ACME challenge issues
3. Verify DNS records point to correct IPs:
   - *.korenet.cloud → 20.242.190.224
   - *.korenet.vip → 20.242.190.224

### Priority 4: Service Dependencies
1. Fix RabbitMQ image pull (message queue)
2. Fix Redis image pull (caching)
3. Ensure all infrastructure services are healthy

## 🎯 Current Infrastructure State

**Working**:
- AKS cluster nodes (27 nodes ready)
- PostgreSQL database
- Bastion host
- Load balancers and NSG rules
- Ingress controller

**Broken**:
- API pods (crashing)
- Redis (image pull)
- RabbitMQ (image pull)
- SSL certificates (not ready)
- V13 API (image pull)

## 📊 Summary

The Azure network infrastructure (NSG rules, load balancers) has been successfully fixed. The remaining issues are at the application layer:
1. Backend pods are failing (crashes and image pulls)
2. SSL certificates need DNS validation
3. Critical infrastructure services (Redis, RabbitMQ) are unavailable

**Next Action**: Fix backend pod issues to restore API functionality.
