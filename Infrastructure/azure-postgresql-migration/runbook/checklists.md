# Azure PostgreSQL Migration Runbook

This runbook provides comprehensive checklists and procedures for migrating PostgreSQL databases to Azure PostgreSQL Flexible Server.

## Table of Contents

1. [Pre-Migration Checklist](#pre-migration-checklist)
2. [Infrastructure Provisioning Checklist](#infrastructure-provisioning-checklist)
3. [Migration Execution Checklist](#migration-execution-checklist)
4. [Cutover Checklist](#cutover-checklist)
5. [Post-Migration Checklist](#post-migration-checklist)
6. [Rollback Procedures](#rollback-procedures)
7. [Stakeholder Communication Templates](#stakeholder-communication-templates)
8. [Troubleshooting Guide](#troubleshooting-guide)

---

## Pre-Migration Checklist

### Source Database Assessment

- [ ] **Database Inventory**
  - Document database name, size, and version
  - List all schemas and their purposes
  - Identify table count and total row count
  - Document index count and types

- [ ] **Extension Compatibility**
  - List all installed extensions: `SELECT * FROM pg_extension;`
  - Verify each extension is supported in Azure PostgreSQL Flexible Server
  - Document any unsupported extensions and mitigation plans
  - Common unsupported: `pg_cron` (use Azure Automation), `postgis` (check version compatibility)

- [ ] **Connection Analysis**
  - Document current connection pool settings
  - Identify peak connection counts
  - List all applications connecting to the database
  - Document connection string formats used

- [ ] **Performance Baseline**
  - Capture current query performance metrics
  - Document slow query log settings
  - Record average query response times
  - Note peak load periods

- [ ] **Security Assessment**
  - List all database users and roles
  - Document permission grants
  - Identify any row-level security policies
  - Note encryption settings (at-rest, in-transit)

### Stakeholder Approvals

- [ ] **Technical Approval**
  - DBA team sign-off
  - Application team sign-off
  - Security team sign-off
  - Network team sign-off

- [ ] **Business Approval**
  - Maintenance window approved
  - Rollback criteria defined
  - Success criteria defined
  - Communication plan approved

### Environment Preparation

- [ ] **Network Requirements**
  - VNet/subnet configured (if using private access)
  - Firewall rules documented
  - DNS configuration planned
  - VPN/ExpressRoute connectivity verified (if applicable)

- [ ] **Tooling**
  - Azure CLI installed and authenticated
  - Terraform installed (if using IaC)
  - PostgreSQL client tools installed (pg_dump, pg_restore, psql)
  - Monitoring tools configured

- [ ] **Credentials**
  - Azure service principal created with required permissions
  - Source database credentials secured
  - Key Vault access configured
  - Secrets rotation plan documented

---

## Infrastructure Provisioning Checklist

### Azure Resource Provisioning

- [ ] **Resource Group**
  - Created in appropriate region
  - Tags applied (Project, Environment, Owner, CostCenter)
  - RBAC permissions configured

- [ ] **PostgreSQL Flexible Server**
  - Server name follows naming convention
  - Appropriate SKU selected based on workload
  - Storage size matches requirements (with growth buffer)
  - PostgreSQL version matches or exceeds source
  - High availability configured (if required)
  - Backup retention set appropriately
  - Geo-redundant backup enabled (if required)

- [ ] **Networking**
  - Private endpoint configured (recommended for production)
  - Or firewall rules configured for public access
  - Private DNS zone created and linked
  - Network security groups configured

- [ ] **Server Parameters**
  - `wal_level = logical` (for DMS migrations)
  - `max_replication_slots >= 10`
  - `max_wal_senders >= 10`
  - `shared_preload_libraries` configured
  - Logging parameters set

- [ ] **Database Created**
  - Target database created
  - Character set matches source (UTF8)
  - Collation matches source

- [ ] **Key Vault Integration**
  - Connection strings stored
  - Admin password stored
  - Application credentials stored
  - Access policies configured

- [ ] **Monitoring**
  - Log Analytics workspace created
  - Diagnostic settings enabled
  - Alerts configured (CPU, storage, connections)
  - Dashboard created

### Verification

- [ ] **Connectivity Test**
  - Can connect from migration server
  - Can connect from application servers
  - SSL/TLS working correctly
  - Connection pooling tested

---

## Migration Execution Checklist

### Option A: pg_dump/pg_restore Migration

- [ ] **Pre-Migration**
  - Source backup created
  - Disk space verified on migration server
  - Network bandwidth adequate
  - Maintenance window communicated

- [ ] **Schema Migration**
  - Schema-only dump completed
  - Schema restored to target
  - Schema objects verified (tables, indexes, constraints)
  - Extensions created on target

- [ ] **Data Migration**
  - Full dump initiated
  - Dump file integrity verified
  - Restore initiated with parallel jobs
  - Restore completed without critical errors

- [ ] **Post-Data Tasks**
  - Sequences updated to current values
  - ANALYZE run on all tables
  - Index statistics updated
  - Constraints re-enabled (if disabled)

### Option B: Azure DMS Migration

- [ ] **DMS Setup**
  - DMS service provisioned
  - DMS project created
  - Network connectivity verified
  - Source replication configured

- [ ] **Migration Task**
  - Task created with correct mappings
  - Initial full load started
  - Full load completed
  - Continuous replication active

- [ ] **Replication Monitoring**
  - Replication lag monitored
  - Error logs reviewed
  - Data validation performed
  - Cutover readiness confirmed

---

## Cutover Checklist

### Pre-Cutover (T-24 hours)

- [ ] **Final Validation**
  - Row counts match between source and target
  - Critical table checksums verified
  - Sequence values synchronized
  - All indexes present on target

- [ ] **Communication**
  - Stakeholders notified of cutover window
  - Support teams on standby
  - Rollback team identified
  - Communication channels established

- [ ] **Preparation**
  - Cutover scripts tested
  - Rollback scripts tested
  - Connection string updates prepared
  - DNS changes prepared (if applicable)

### Cutover Execution (T-0)

- [ ] **Traffic Freeze**
  - Application set to read-only mode
  - Write traffic confirmed stopped
  - Active connections drained
  - Freeze marker created on source

- [ ] **Final Sync**
  - Replication lag at zero (DMS)
  - Or final incremental dump/restore completed
  - Data validation passed
  - No errors in logs

- [ ] **Connection Switch**
  - Connection strings updated in Key Vault
  - Application configuration updated
  - DNS records updated (if applicable)
  - Cache cleared (if applicable)

- [ ] **Validation**
  - Application connectivity verified
  - Smoke tests passed
  - Critical transactions tested
  - Performance acceptable

- [ ] **Go/No-Go Decision**
  - All validation checks passed
  - No critical errors
  - Performance within acceptable range
  - Stakeholder approval obtained

### Post-Cutover (T+1 to T+72 hours)

- [ ] **Monitoring**
  - Error rates monitored
  - Performance metrics tracked
  - User feedback collected
  - Support tickets monitored

- [ ] **Stabilization**
  - Query performance optimized
  - Connection pool tuned
  - Alerts tuned to reduce noise
  - Documentation updated

---

## Post-Migration Checklist

### Immediate (T+0 to T+24 hours)

- [ ] **Verification**
  - All applications functional
  - No data integrity issues
  - Performance acceptable
  - No security incidents

- [ ] **Documentation**
  - Migration log archived
  - Lessons learned documented
  - Runbook updated
  - Architecture diagrams updated

### Short-term (T+24 to T+72 hours)

- [ ] **Security**
  - Credentials rotated (run rotate_secrets.sh)
  - Old credentials invalidated
  - Access logs reviewed
  - Security scan completed

- [ ] **Optimization**
  - Query performance analyzed
  - Index usage reviewed
  - Connection pool optimized
  - Resource utilization assessed

### Long-term (T+72 hours to T+30 days)

- [ ] **Source Decommission**
  - Source database backed up (final)
  - Source database stopped
  - Source resources deallocated
  - Cost savings verified

- [ ] **Compliance**
  - Audit trail complete
  - Compliance documentation updated
  - Data retention policies applied
  - Disaster recovery tested

---

## Rollback Procedures

### Rollback Triggers

Initiate rollback if ANY of the following occur:

1. **Critical Application Failure**
   - Core functionality broken for > 15 minutes
   - Data corruption detected
   - Security breach identified

2. **Data Integrity Issues**
   - Row count mismatch > 0.1%
   - Checksum validation failed
   - Missing critical data

3. **Performance Degradation**
   - Response time > 3x baseline for > 30 minutes
   - Error rate > 5% for > 15 minutes
   - Connection failures > 10% for > 10 minutes

### Rollback Steps

1. **Immediate Actions**
   ```bash
   # Notify stakeholders
   # Stop application traffic to target
   
   # Execute rollback script
   ./scripts/rollback.sh --config ../config/cutover.env
   ```

2. **Verification**
   - Confirm source database accessible
   - Verify application connectivity to source
   - Run smoke tests against source
   - Monitor error rates

3. **Communication**
   - Notify all stakeholders of rollback
   - Document reason for rollback
   - Schedule post-mortem meeting

### Rollback Limitations

- Data written to target after cutover may be lost
- If source was modified after cutover, reconciliation required
- Rollback window limited by source availability

---

## Stakeholder Communication Templates

### Pre-Migration Notification (T-7 days)

```
Subject: [PLANNED] PostgreSQL Database Migration - [DATE]

Team,

We are planning a database migration from [SOURCE] to Azure PostgreSQL Flexible Server.

Scheduled Date: [DATE]
Maintenance Window: [START TIME] - [END TIME] [TIMEZONE]
Expected Downtime: [DURATION]

Impact:
- [APPLICATION 1] will be in read-only mode during migration
- [APPLICATION 2] may experience brief connectivity interruptions

Actions Required:
- Review and acknowledge this notification
- Ensure no critical batch jobs are scheduled during the window
- Contact [DBA TEAM] with any concerns

Rollback Plan:
- If critical issues occur, we will rollback to the source database
- Rollback decision will be made within [X] minutes of cutover

Contact:
- Primary: [NAME] - [EMAIL/PHONE]
- Secondary: [NAME] - [EMAIL/PHONE]

Thank you for your cooperation.
```

### Cutover Start Notification (T-0)

```
Subject: [IN PROGRESS] PostgreSQL Migration Started

Team,

The PostgreSQL database migration has begun.

Start Time: [TIME] [TIMEZONE]
Expected Completion: [TIME] [TIMEZONE]

Current Status: [STATUS]

We will send updates every [X] minutes until completion.

Contact for urgent issues: [PHONE NUMBER]
```

### Cutover Complete Notification

```
Subject: [COMPLETED] PostgreSQL Migration Successful

Team,

The PostgreSQL database migration has been completed successfully.

Completion Time: [TIME] [TIMEZONE]
Total Duration: [DURATION]

New Database:
- Host: [NEW HOST]
- Applications should automatically use new connection strings

Monitoring Period:
- We are in enhanced monitoring for the next 72 hours
- Report any issues immediately to [CONTACT]

Thank you for your patience during this migration.
```

### Rollback Notification

```
Subject: [ALERT] PostgreSQL Migration Rolled Back

Team,

The PostgreSQL database migration has been rolled back due to [REASON].

Rollback Time: [TIME] [TIMEZONE]

Current Status:
- Applications are now connected to the original database
- All functionality should be restored

Root Cause:
- [BRIEF DESCRIPTION]

Next Steps:
- Post-mortem scheduled for [DATE/TIME]
- New migration date TBD

We apologize for any inconvenience.
```

---

## Troubleshooting Guide

### Common Issues

#### Connection Failures

**Symptom**: Cannot connect to target database

**Checks**:
1. Verify firewall rules allow your IP
2. Check SSL mode in connection string
3. Verify username format (user@servername for some clients)
4. Test with psql directly

**Resolution**:
```bash
# Test connection
psql "host=<server>.postgres.database.azure.com port=5432 dbname=<db> user=<user> sslmode=require"

# Check firewall rules
az postgres flexible-server firewall-rule list --resource-group <rg> --name <server>
```

#### Replication Lag (DMS)

**Symptom**: DMS replication lag increasing

**Checks**:
1. Check source database load
2. Verify network bandwidth
3. Check DMS service health
4. Review DMS task logs

**Resolution**:
- Reduce source database load during migration
- Increase DMS SKU if needed
- Check for long-running transactions on source

#### Slow Restore Performance

**Symptom**: pg_restore taking longer than expected

**Checks**:
1. Check target server CPU/IO metrics
2. Verify parallel jobs setting
3. Check for blocking queries

**Resolution**:
```bash
# Increase parallel jobs
pg_restore --jobs=8 ...

# Temporarily increase maintenance_work_mem
ALTER SYSTEM SET maintenance_work_mem = '2GB';
SELECT pg_reload_conf();
```

#### Missing Extensions

**Symptom**: Extension not available on target

**Checks**:
1. List available extensions: `SELECT * FROM pg_available_extensions;`
2. Check Azure documentation for supported extensions

**Resolution**:
- Use alternative extension if available
- Implement functionality in application layer
- Request extension support from Azure (if critical)

#### Sequence Mismatch

**Symptom**: Duplicate key errors after migration

**Checks**:
1. Compare sequence values between source and target
2. Check for gaps in sequence

**Resolution**:
```sql
-- Update sequence to max value + buffer
SELECT setval('sequence_name', (SELECT MAX(id) FROM table_name) + 1000);
```

### Emergency Contacts

| Role | Name | Contact |
|------|------|---------|
| DBA Lead | [NAME] | [EMAIL/PHONE] |
| Application Owner | [NAME] | [EMAIL/PHONE] |
| Azure Support | Microsoft | [SUPPORT TICKET] |
| Security Team | [NAME] | [EMAIL/PHONE] |

---

## Approval Sign-off

| Role | Name | Date | Signature |
|------|------|------|-----------|
| DBA Lead | | | |
| Application Owner | | | |
| Security Lead | | | |
| Operations Lead | | | |
| Project Manager | | | |

---

*Document Version: 1.0*
*Last Updated: [DATE]*
*Next Review: [DATE]*
