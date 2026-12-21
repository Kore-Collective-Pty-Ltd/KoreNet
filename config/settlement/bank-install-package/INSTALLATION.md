# KoreNet Settlement Configuration - Installation Guide

## Prerequisites

Before installing the KoreNet settlement configuration, ensure you have:

1. **KoreNet API Access**: Valid API credentials from KoreNet
2. **SWIFT/BIC Code**: Your bank's official SWIFT code
3. **Regulatory Approval**: Confirmation of compliance with local regulations
4. **Technical Contact**: Designated integration contact at your bank

## Installation Steps

### Step 1: Obtain Your Bank Configuration

Contact KoreNet integration team or download your bank-specific configuration from the KoreNet Partner Portal.

If creating a new configuration, use the template:

```bash
cp templates/bank-settlement-template.yaml your-bank-settlement.yaml
```

### Step 2: Configure Bank Identity

Edit the configuration file and update the bank identity section:

```yaml
bankCode: YOUR_BANK_CODE        # e.g., "FNB", "CITI", "BARCLAYS"
bankName: "Your Bank Legal Name"
swiftCode: "YOURSWIFTCODE"      # 8 or 11 character SWIFT/BIC
```

### Step 3: Set Posting Mode

Choose the appropriate posting mode for your integration:

```yaml
postingMode: AUTOMATED    # Options: AUTOMATED, MANUAL, HYBRID
settlementType: REAL_TIME # Options: REAL_TIME, SAME_DAY, T_PLUS_1, T_PLUS_2, BATCH
```

**Posting Mode Selection Guide:**

| Your Capability | Recommended Mode |
|-----------------|------------------|
| Full API integration with real-time processing | AUTOMATED |
| Correspondent banking with prefunding | MANUAL |
| API for standard transactions, manual for high-value | HYBRID |

### Step 4: Configure Payment Rails

For each payment rail your bank supports, configure the posting rules:

```yaml
postingRules:
  domestic:
    eft:
      mode: AUTOMATED
      settlementType: SAME_DAY
      cutoffTime: "16:00"
    rtgs:
      mode: AUTOMATED
      settlementType: REAL_TIME
      cutoffTime: "17:00"
  international:
    swift:
      mode: AUTOMATED
      settlementType: T_PLUS_1
      cutoffTime: "14:00"
```

### Step 5: Set Thresholds

Configure your transaction thresholds:

```yaml
thresholds:
  autoPostingLimit: 50000000      # Maximum amount for auto-posting (in base currency)
  manualReviewThreshold: 150000000 # Amount triggering manual review
  requiresDualApproval: 500000000  # Amount requiring dual approval
```

### Step 6: Configure PASA Integration (South Africa Only)

For South African banks, configure PASA rail integration:

```yaml
pasaIntegration:
  enabled: true
  nodeDeskRequired: false
  autoConfirmation: true
```

**Important**: Funds must NOT be marked as credited until PASA rails have crossed the node desk.

### Step 7: Validate Configuration

Use the KoreNet validation tool to verify your configuration:

```bash
korenet-cli validate-settlement-config your-bank-settlement.yaml
```

Or via API:

```bash
curl -X POST https://api.korenet.cloud/v1/settlement/validate \
  -H "Authorization: Bearer YOUR_API_TOKEN" \
  -H "Content-Type: application/yaml" \
  --data-binary @your-bank-settlement.yaml
```

### Step 8: Deploy Configuration

#### Option A: API Upload

```bash
curl -X PUT https://api.korenet.cloud/v1/settlement/config \
  -H "Authorization: Bearer YOUR_API_TOKEN" \
  -H "Content-Type: application/yaml" \
  --data-binary @your-bank-settlement.yaml
```

#### Option B: Partner Portal

1. Log in to https://partner.korenet.cloud
2. Navigate to Settings > Settlement Configuration
3. Upload your configuration file
4. Review and confirm

#### Option C: Direct Integration

Place the configuration file in your KoreNet integration endpoint:

```
/config/settlement/your-bank-settlement.yaml
```

### Step 9: Test Integration

Run the integration test suite:

```bash
korenet-cli test-settlement --config your-bank-settlement.yaml --mode sandbox
```

Verify:
- [ ] Domestic payments process correctly
- [ ] International SWIFT messages are formatted properly
- [ ] Thresholds trigger appropriate workflows
- [ ] Cutoff times are respected

### Step 10: Go Live

Once testing is complete:

1. Request production activation from KoreNet
2. Update configuration to production endpoints
3. Monitor initial transactions closely
4. Confirm ULL (Universal Ledger Layer) synchronization

## Troubleshooting

### Common Issues

**Issue**: Configuration validation fails
**Solution**: Check YAML syntax and ensure all required fields are present

**Issue**: Transactions stuck in VISIBLE state
**Solution**: Verify PASA rail confirmation is being received (ZA banks)

**Issue**: Auto-posting not working
**Solution**: Confirm `postingMode: AUTOMATED` and check threshold limits

### Support Contacts

- Technical Support: integration@korenet.cloud
- Emergency Hotline: +27 11 XXX XXXX (24/7)
- Documentation: https://docs.korenet.cloud/settlement

## Configuration Updates

To update your configuration:

1. Download current configuration from Partner Portal
2. Make necessary changes
3. Validate using the validation tool
4. Deploy using the same method as initial installation
5. Monitor for any issues

**Note**: Configuration changes take effect within 5 minutes of deployment.
