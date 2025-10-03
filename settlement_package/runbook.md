# KoreNet Settlement Runbook

## 🎯 Overview
This runbook provides step-by-step procedures for secure settlement processing with full compliance and auditability.

## 🔐 Security Prerequisites

### Key Management
```bash
# Use secure key management solutions:

# Option 1: Cloud KMS (Recommended)
export SETTLEMENT_INITIATOR_KEY="gcpkms://projects/korenet/locations/eu/keyRings/settlement/cryptoKeys/initiator"
export SETTLEMENT_APPROVER_KEY="gcpkms://projects/korenet/locations/eu/keyRings/settlement/cryptoKeys/approver"  
export SETTLEMENT_OPERATOR_KEY="gcpkms://projects/korenet/locations/eu/keyRings/settlement/cryptoKeys/operator"

# Option 2: HashiCorp Vault
export SETTLEMENT_INITIATOR_KEY="vault://settlement/keys/initiator"
```

### Environment Setup
```bash
# Install dependencies
npm install ethers fs
pip install eth-account eth-utils python-dotenv

# Network configuration
cp config/network_config.example.json config/network_config.json
```

## 🚀 Settlement Execution Workflow

### Phase 1: Preparation & Validation
```bash
# 1.1 Verify compliance pre-requisites
python3 scripts/compliance_validator.py settlement_instruction.json

# 1.2 Validate settlement parameters
python3 scripts/validate_settlement.py --file settlement_instruction.json --strict
```

### Phase 2: Clearing Process
```bash
# 2.1 Initiate settlement signing
export SETTLEMENT_INITIATOR_KEY="your_secure_key_reference"
python3 scripts/settlement_process.py

# 2.2 Verify digital signature  
node scripts/verify_signature.js settlement_signed.json

# 2.3 High-value approval (if amount > €5M)
export SETTLEMENT_APPROVER_KEY="your_secure_approver_key"
python3 scripts/approve_settlement.py settlement_signed.json
```

### Phase 3: Blockchain Anchoring
```bash
# 3.1 Anchor settlement hash on Ethereum
export ANCHOR_KEY="your_anchor_key"
node scripts/anchor_hash.js settlement_signed.json

# 3.2 Verify anchor transaction
node scripts/verify_anchor.js --tx <transaction_hash>
```

### Phase 4: Settlement Execution
```bash
# 4.1 Execute ETH transfer
export SETTLEMENT_OPERATOR_KEY="your_operator_key" 
node scripts/send_eth.js settlement_signed.json

# 4.2 Verify settlement transaction
node scripts/verify_settlement.js --tx <settlement_tx_hash>
```

### Phase 5: Accounting & Reconciliation
```bash
# 5.1 Record ledger entry
psql -h korenet-db -d settlements -f sql/ledger_insert.sql --set settlement_id="SETT-KCSA-20251001-0001"

# 5.2 Generate audit bundle
python3 scripts/audit_bundle.py settlement_signed.json

# 5.3 Archive settlement package
python3 scripts/archive_settlement.py --bundle settlement_bundle.zip --vault korevault-prod
```

## 🚨 Emergency Procedures

### Transaction Failure
```bash
# 1. Check transaction status
node scripts/check_transaction.js --tx <transaction_hash>

# 2. Execute contingency settlement
python3 scripts/contingency_settlement.py --original settlement_signed.json --retry

# 3. Update ledger status  
psql -h korenet-db -d settlements -c "UPDATE ledger_entries SET status='FAILED' WHERE settlement_id='SETT-KCSA-20251001-0001'"
```

### Compliance Breach
```bash
# 1. Immediate settlement freeze
python3 scripts/freeze_settlement.py --id SETT-KCSA-20251001-0001 --reason "compliance_breach"

# 2. Notify compliance officer
python3 scripts/alert_compliance.py --severity HIGH --settlement SETT-KCSA-20251001-0001

# 3. Initiate investigation workflow
python3 scripts/create_incident.py --type COMPLIANCE --settlement SETT-KCSA-20251001-0001
```

## 📊 Monitoring & Reporting

### Real-time Monitoring
```bash
# Monitor settlement pipeline
python3 scripts/monitor_settlements.py --status PENDING,CLEARING,SETTLING

# Dashboard generation
python3 scripts/generate_dashboard.py --output settlement_dashboard.html
```

### Daily Reconciliation
```bash
# End-of-day settlement reconciliation
python3 scripts/daily_reconciliation.py --date 2025-10-01

# Regulatory reporting
python3 scripts/generate_mica_report.py --period DAILY --date 2025-10-01
```

## 🔐 Compliance Sign-off

Each settlement requires documented approval:

```bash
# Generate compliance certificate
python3 scripts/generate_certificate.py --settlement SETT-KCSA-20251001-0001 --officer bryan.kore@korenet.cloud

# Archive compliance evidence
python3 scripts/archive_compliance.py --settlement SETT-KCSA-20251001-0001 --bucket korenet-compliance-eu
```

## 📞 Escalation Contacts

| Role | Contact | Escalation Path |
|------|---------|-----------------|
| Settlement Operator | ops@korenet.cloud | Primary |
| Compliance Officer | compliance@korenet.cloud | Regulatory Issues |
| Technical Lead | tech@korenet.cloud | System Failures |
| Security Incident | soc@korenet.cloud | Security Breaches |

## 📋 Checklists

### Pre-Settlement Checklist
- [ ] All compliance checks passed
- [ ] KYC/AML clearance confirmed
- [ ] Vault capacity verified
- [ ] Counterparty wallet validated
- [ ] Dual approval obtained (if required)
- [ ] Network connectivity verified
- [ ] Key management system accessible

### Post-Settlement Checklist
- [ ] Transaction hash confirmed
- [ ] Ledger entry recorded
- [ ] Audit trail complete
- [ ] Blockchain anchoring verified
- [ ] Reconciliation completed
- [ ] Compliance certificate generated
- [ ] Settlement package archived

## 🔧 Troubleshooting

### Common Issues

**Issue: Signature verification fails**
```bash
# Solution: Verify hash consistency
python3 scripts/verify_hash_consistency.py settlement_signed.json
```

**Issue: Insufficient gas for transaction**
```bash
# Solution: Adjust gas limits in network config
node scripts/estimate_gas.js --settlement settlement_signed.json
```

**Issue: Compliance validation errors**
```bash
# Solution: Review compliance rules
python3 scripts/compliance_validator.py --verbose settlement_instruction.json
```

## 📚 Additional Resources

- [Compliance Framework](compliance/regulatory_framework.md)
- [Audit Log](compliance/audit_log.md)
- [API Documentation](docs/api_reference.md)
- [Security Best Practices](docs/security_guidelines.md)
