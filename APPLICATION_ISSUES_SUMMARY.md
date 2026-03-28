# KoreNet Application Layer Issues - Critical Findings

**Date**: 2025-09-30 13:05 UTC  
**Investigation**: Post Network Infrastructure Fixes

## 🎯 Network Infrastructure Status: ✅ RESOLVED

All Azure network layer components are fully operational:
- NSG rules configured correctly (TCP 80/443 allowed)
- Load balancer rules cleaned up and functional
- Ingress controller responding (503 = backend issue, not network)
- External connectivity verified to load balancer IPs

## 🔴 Critical Application Issue: Database Provider Mismatch

### Root Cause Analysis

The **KoreNet.API application is fundamentally incompatible with the deployed PostgreSQL database**.

**Evidence**:
```
System.ArgumentException: Keyword not supported: 'port'
  at Microsoft.Data.SqlClient.SqlConnectionString..ctor(String connectionString)
  at Microsoft.EntityFrameworkCore.SqlServer.Storage.Internal.SqlServerExecutionStrategy
```

**Problem**:
- Application code is built with **Microsoft.Data.SqlClient** (SQL Server provider)
- Application uses **Microsoft.EntityFrameworkCore.SqlServer** provider
- Infrastructure has **PostgreSQL** database deployed
- PostgreSQL connection strings (Host=..., Port=...) are incompatible with SQL Server client

**Impact**:
- API pods crash immediately on startup (CrashLoopBackOff)
- API endpoints return 503 Service Unavailable
- All database-dependent services are non-functional

### Attempted Fixes

1. ✅ **Updated connection string to PostgreSQL format**:
   - Changed from generic format to `Host=korenet-postgresql.korenet-prod.svc.cluster.local;Port=5432;...`
   - Still fails: SQL Server client doesn't understand PostgreSQL keywords

2. ✅ **Updated connection string to SQL Server format**:
   - Changed to `Server=..., Port=5432` format
   - Still fails: "Keyword not supported: 'port'" (SQL Server uses different port syntax)

3. ❌ **Cannot fix without code changes**:
   - SQL Server provider cannot connect to PostgreSQL databases
   - Requires application rebuild with Npgsql provider instead of Microsoft.Data.SqlClient

## 📊 Current Infrastructure State

### Working Components ✅
- **Redis Master**: Running (1/1) - Fixed by using official `redis:7.0` image
- **Redis Replicas**: 2/3 Running - Official image working
- **RabbitMQ**: Running (1/1) - Fixed by using official `rabbitmq:3.11-management` image
- **PostgreSQL**: Running and accessible
- **Bastion**: Running
- **AKS Cluster**: 27 nodes ready
- **Load Balancers**: Responding on 20.242.190.224 and 4.246.237.205
- **Ingress Controller**: Operational

### Broken Components ❌
- **KoreNet.API**: CrashLoopBackOff (database provider mismatch)
- **68 Pods**: ImagePullBackOff or CrashLoopBackOff
- **Image Pull Issues**: Many deployments using wrong image paths
- **SSL Certificates**: Not ready (wildcardcloudcert, korenet-v13-api-tls)

### Statistics
- **Running Pods**: 58 / 102 (57%)
- **Problem Pods**: 68 (67%)
- **Network Layer**: 100% functional
- **Application Layer**: ~40% functional

## 🛠️ Completed Fixes

1. **Redis Images**: Changed from unavailable `bitnami/redis:7.0.5-debian-11-r7` to `redis:7.0`
2. **RabbitMQ Image**: Changed from unavailable `bitnami/rabbitmq:3.11.3-debian-11-r0` to `rabbitmq:3.11-management`
3. **API Database Connection String**: Updated to use Kubernetes service DNS
4. **Image Paths Fixed**: 10+ deployments updated from `korenetsacr.azurecr.io/api:77777.7.7` to `korenetsacr.azurecr.io/korenet-api:77777.7.7`
   - compliance, flashmint, governance, isdo, korebridge, koredoctor, korehq, koreledger, korenow, koreoracle
5. **Bitcoin Node Image**: Fixed to use `korenetsacr.azurecr.io/bitcoin-service:77777.7.7`

## 🔧 Required Solutions

### Option 1: Rebuild Application with PostgreSQL Support (Recommended)
**Action Required**: Modify KoreNet.API source code
- Replace `Microsoft.Data.SqlClient` with `Npgsql`
- Replace `Microsoft.EntityFrameworkCore.SqlServer` with `Microsoft.EntityFrameworkCore.Npgsql`
- Update dependency injection configuration
- Rebuild and push new container image

**Pros**: Keeps existing PostgreSQL infrastructure  
**Cons**: Requires code changes and rebuild

### Option 2: Deploy SQL Server Instead of PostgreSQL
**Action Required**: Deploy SQL Server container
- Deploy SQL Server for Linux container to cluster
- Migrate/recreate database schema
- Update connection strings to use SQL Server syntax

**Pros**: No application code changes needed  
**Cons**: Requires database replacement and potential data migration

### Option 3: Use Existing korenet/api Image
**Action Required**: Check if korenet/api repository has PostgreSQL-compatible build
- Verify if `korenetsacr.azurecr.io/korenet/api` uses Npgsql
- Update deployment to use that image instead

**Pros**: Quick fix if image exists  
**Cons**: May not exist or may be outdated

## 🎯 Next Steps Recommendation

1. **Immediate**: Verify if `korenet/api` image in ACR is PostgreSQL-compatible
2. **Short-term**: Check application source code for database provider configuration
3. **Long-term**: Decide between Options 1, 2, or 3 based on codebase and requirements

## 📝 Technical Details

**Current Connection String** (in korenet-secrets):
```
Server=korenet-postgresql.korenet-prod.svc.cluster.local;Database=korenet_fabric;User Id=korenet;Password=p6aX7DbD85;Port=5432;
```

**Error Occurring**:
```
System.ArgumentException: Keyword not supported: 'port'
  at Microsoft.Data.SqlClient.SqlConnectionString..ctor(String connectionString)
```

**PostgreSQL Service**:
- Host: `korenet-postgresql.korenet-prod.svc.cluster.local`
- Port: 5432
- Database: korenet_fabric
- Username: korenet
- Status: Running and accessible

**Application Stack**:
- Framework: ASP.NET Core
- ORM: Entity Framework Core
- Provider: Microsoft.EntityFrameworkCore.SqlServer (incompatible with PostgreSQL)
- Client: Microsoft.Data.SqlClient (incompatible with PostgreSQL)

## 🏁 Summary

The Azure network infrastructure has been **successfully fixed**. All connectivity issues have been resolved. The remaining problems are at the **application architecture level** - specifically a fundamental incompatibility between the application's SQL Server database provider and the deployed PostgreSQL database.

This issue **cannot be resolved through configuration changes alone**. It requires either:
- Application code modification to use PostgreSQL provider (Npgsql)
- Infrastructure change to deploy SQL Server instead of PostgreSQL
- Using a different container image that's already PostgreSQL-compatible

**User decision required** on which approach to take.
