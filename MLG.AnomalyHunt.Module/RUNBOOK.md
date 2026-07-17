# MLG Banking Anomaly Hunt - Operational Runbook

## Overview

This runbook provides operational procedures for the MLG Banking Anomaly Hunt system.

## Daily Operations

### 1. Morning Check

```bash
# Check system health
dotnet run -- health-check

# View dashboard
dotnet run -- dashboard

# Check for new cases detected overnight
dotnet run -- export-index --window-start $(date -d "yesterday" +%Y-%m-%d) --output daily_cases.csv
```

### 2. Ingestion Schedule

Run ingestion for each bank's daily statement exports:

```bash
# South African banks (ZAR)
dotnet run -- ingest --bank ABSA --path /data/daily/absa_$(date +%Y%m%d).csv
dotnet run -- ingest --bank FNB --path /data/daily/fnb_$(date +%Y%m%d).csv
dotnet run -- ingest --bank CAPITEC --path /data/daily/capitec_$(date +%Y%m%d).csv

# US banks (USD)
dotnet run -- ingest --bank BOA --path /data/daily/boa_$(date +%Y%m%d).csv
dotnet run -- ingest --bank CIRCLE_ONE --path /data/daily/circle_one_$(date +%Y%m%d).csv

# SWIFT gpi events
dotnet run -- ingest --bank ALL --path /data/swift/gpi_$(date +%Y%m%d).json --source-type SWIFT_GPI
```

### 3. Detection Run

```bash
# Run detection for last 7 days
dotnet run -- detect --window $(date -d "7 days ago" +%Y-%m-%d)..$(date +%Y-%m-%d)
```

### 4. Evidence Pack Generation

```bash
# Build packs for new cases
dotnet run -- build-case-packs
```

## Incident Response

### High Severity Case Detected (Level 4-5)

1. **Immediate Actions**
   ```bash
   # Get case details
   dotnet run -- case-details --case-id <CASE_ID>
   
   # Generate evidence pack immediately
   dotnet run -- build-case-packs --case-id <CASE_ID>
   ```

2. **Review Evidence**
   - Open `/cases/{bank}/{yyyy}/{mm}/{case_id}/case_summary.pdf`
   - Review timeline annex for sequence of events
   - Verify LICK signatures and UV verification status

3. **Bank Contact**
   - Use `bank_ask.json` to formulate questions
   - Document all communications
   - Update case status:
     ```bash
     dotnet run -- update-case --case-id <CASE_ID> --status BANK_CONTACTED
     ```

4. **Escalation**
   - Severity 5: Immediate escalation to compliance team
   - Severity 4: Escalation within 4 hours

### False Positive Investigation

1. **Verify Detection**
   ```bash
   # Review matched conditions
   dotnet run -- case-details --case-id <CASE_ID> --show-conditions
   ```

2. **Check Notification Evidence**
   - Verify notification records exist
   - Check for delayed notifications within SLA

3. **Mark as False Positive**
   ```bash
   dotnet run -- update-case --case-id <CASE_ID> --status FALSE_POSITIVE --reason "Notification found in alternate channel"
   ```

## Troubleshooting

### Ingestion Failures

**Symptom**: Ingestion command fails with parsing errors

**Resolution**:
1. Check file format matches expected format
2. Verify column headers
3. Check for encoding issues (UTF-8 required)
4. Review adapter logs for specific errors

```bash
# Run with verbose logging
MLG_LOG_LEVEL=Debug dotnet run -- ingest --bank ABSA --path /data/file.csv
```

### Database Connection Issues

**Symptom**: "Connection refused" or timeout errors

**Resolution**:
1. Verify PostgreSQL is running
2. Check connection string in appsettings.json
3. Verify network connectivity
4. Check database user permissions

```bash
# Test connection
psql -h localhost -U postgres -d mlg_anomaly_hunt -c "SELECT 1"
```

### LICK Signing Failures

**Symptom**: Evidence packs missing LICK signatures

**Resolution**:
1. Check Azure Key Vault connectivity
2. Verify KORE_LICK_HMAC_KEY environment variable
3. Check Key Vault permissions

```bash
# Test Key Vault access
az keyvault secret show --vault-name korenet-kv --name KORE-LICK-HMAC-KEY
```

### Correlation Engine Issues

**Symptom**: Transactions not being correlated

**Resolution**:
1. Verify identifier extraction is working
2. Check correlation thresholds
3. Review fuzzy matching settings

```bash
# Run correlation with debug logging
MLG_LOG_LEVEL=Debug dotnet run -- correlate --transaction-id <TXN_ID>
```

## Maintenance

### Weekly Tasks

1. **Database Maintenance**
   ```bash
   # Vacuum and analyze
   psql -h localhost -U postgres -d mlg_anomaly_hunt -c "VACUUM ANALYZE"
   ```

2. **Archive Old Cases**
   ```bash
   # Archive cases older than 6 months
   dotnet run -- archive-cases --older-than 180
   ```

3. **Review Detection Metrics**
   ```bash
   dotnet run -- metrics --period weekly
   ```

### Monthly Tasks

1. **Full Detection Run**
   ```bash
   # Run detection for full 18-month window
   dotnet run -- detect --window $(date -d "18 months ago" +%Y-%m-%d)..$(date +%Y-%m-%d)
   ```

2. **Threshold Review**
   - Review false positive rate
   - Adjust SLA thresholds if needed
   - Update bank-specific configurations

3. **Security Audit**
   - Verify LICK key rotation
   - Review access logs
   - Check Omnivision chain integrity

## Disaster Recovery

### Database Recovery

1. **Restore from Backup**
   ```bash
   pg_restore -h localhost -U postgres -d mlg_anomaly_hunt /backups/mlg_anomaly_hunt_latest.dump
   ```

2. **Verify Data Integrity**
   ```bash
   dotnet run -- verify-integrity
   ```

### Evidence Pack Recovery

1. **Regenerate Missing Packs**
   ```bash
   dotnet run -- build-case-packs --force
   ```

2. **Verify Signatures**
   ```bash
   dotnet run -- verify-signatures --all
   ```

## Contact Information

- **Technical Support**: devops@korechain.cloud
- **Compliance Team**: compliance@korechain.cloud
- **Emergency Escalation**: +27 XX XXX XXXX

## Appendix

### Status Codes

| Status | Description |
|--------|-------------|
| DETECTED | Case detected by system |
| INVESTIGATING | Under investigation |
| EVIDENCE_COLLECTED | Evidence pack generated |
| BANK_CONTACTED | Bank has been contacted |
| AWAITING_RESPONSE | Waiting for bank response |
| RESOLVED | Issue resolved |
| CLOSED | Case closed |
| FALSE_POSITIVE | Determined to be false positive |

### Severity Definitions

| Level | Response Time | Escalation |
|-------|---------------|------------|
| 5 (CRITICAL) | Immediate | Compliance Director |
| 4 (HIGH) | 4 hours | Compliance Manager |
| 3 (MEDIUM) | 24 hours | Compliance Analyst |
| 2 (LOW) | 72 hours | Standard queue |
| 1 (INFO) | Weekly review | No escalation |
