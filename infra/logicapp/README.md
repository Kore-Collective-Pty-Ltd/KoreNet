# Treasury Genesis Enforcer Logic App

Azure Logic App workflow for Treasury Genesis operational enablement enforcement.

## Overview

This Logic App implements the Treasury Genesis enforcement workflow that validates and enables existing treasury relationships with banking partners. It supports two modes:

- **PRE-GENESIS**: Verification phase with no money movement
- **GENESIS**: Controlled operational testing with small test amounts

## Trigger

HTTP POST to `/treasury/genesis/enforce`

### Request Schema

```json
{
  "bank": "string (required)",
  "treasuryRef": "string (required)",
  "operatingRef": "string (required)",
  "settlementRef": "string (required)",
  "courtesyDepositRef": "string (optional)",
  "currency": "string (required, e.g., ZAR, USD, EUR)",
  "jurisdiction": "string (required)",
  "mode": "string (required, enum: pre-genesis, genesis)",
  "ledger_classification_confirmed": "boolean",
  "callable": "boolean",
  "internal_journal_enabled": "boolean",
  "ops_contact": "string (not TBD)",
  "escalation_contact": "string (not TBD)",
  "testAmount": "number (required for genesis mode)",
  "signature": "string (LICK signature)",
  "timestamp": "string (ISO 8601)"
}
```

## Workflow Steps

### Step 1: LICK Validation
Validates request authenticity by calling the LICK validation endpoint with the provided signature payload. Blocks if invalid.

### Step 2: PRE-GENESIS Checks
Verifies classification flags are present:
- `ledger_classification_confirmed = true`
- `callable = true`
- `internal_journal_enabled = true`

Requires named contacts:
- `ops_contact` (not TBD or empty)
- `escalation_contact` (not TBD or empty)

### Step 3: GENESIS Actions (if mode=genesis)
Executes controlled test actions:
1. Creates `TreasuryJournalRequest` message to Service Bus queue `treasury-journals`
2. Creates `SettlementTestRequest` message to Service Bus queue `treasury-settlement-tests`
3. Awaits confirmations

### Step 4: KRPT Event Emission
Emits KRPT event `TREASURY_GENESIS_ENFORCEMENT` with status and reason codes.

## Response

```json
{
  "status": "PRE-GENESIS | GENESIS_COMPLETE | BLOCKED",
  "bank": "string",
  "mode": "string",
  "reasonCodes": ["array of reason codes"],
  "requiredBankActions": ["array of required actions"],
  "escalationTarget": "string (if BLOCKED)",
  "timestamp": "ISO 8601"
}
```

## Status Codes

| Status | Description |
|--------|-------------|
| `PRE-GENESIS` | Verification complete, ready for Genesis |
| `GENESIS_COMPLETE` | All tests passed, fully operational |
| `BLOCKED` | Missing requirements, see reason codes |

## Reason Codes

| Code | Description |
|------|-------------|
| `LICK_VALIDATION_FAILED` | LICK signature validation failed |
| `CLASSIFICATION_FLAGS_MISSING` | Missing classification confirmation flags |
| `OPS_CONTACT_MISSING` | Named ops contact not provided |
| `ESCALATION_CONTACT_MISSING` | Named escalation contact not provided |
| `CLASSIFICATION_VERIFIED` | Classification flags verified |
| `OPS_CONTACT_VERIFIED` | Ops contact verified |
| `ESCALATION_CONTACT_VERIFIED` | Escalation contact verified |
| `PRE_GENESIS_CHECKS_PASSED` | All pre-genesis checks passed |
| `GENESIS_TESTS_PASSED` | All genesis tests passed |

## Deployment

### Prerequisites

1. Azure CLI installed and authenticated
2. Azure subscription with Logic Apps enabled
3. Service Bus namespace `korenet` with required queues
4. Key Vault `koreconfigsa` with LICK secrets

### Deploy with Azure CLI

```bash
# Login to Azure
az login

# Set subscription
az account set --subscription "<subscription-id>"

# Deploy Logic App
az deployment group create \
  --resource-group korenetprod \
  --template-file ../bicep/logicapp_treasury_genesis_enforcer.bicep \
  --parameters @parameters.json
```

### Deploy with Bicep

```bash
az deployment group create \
  --resource-group korenetprod \
  --template-file ../bicep/logicapp_treasury_genesis_enforcer.bicep \
  --parameters logicAppName=treasury-genesis-enforcer \
               location=southafricanorth
```

### Deploy with Terraform

```bash
cd ../terraform
terraform init
terraform plan -var-file="production.tfvars"
terraform apply -var-file="production.tfvars"
```

## Test Examples

### PRE-GENESIS Blocked (Missing Ops Contact)

```bash
curl -X POST "https://<logic-app-url>/treasury/genesis/enforce" \
  -H "Content-Type: application/json" \
  -d '{
    "bank": "ABSA",
    "treasuryRef": "KORE-TREASURY-001",
    "operatingRef": "KORE-OPERATING-001",
    "settlementRef": "KORE-SETTLEMENT-001",
    "currency": "ZAR",
    "jurisdiction": "ZA",
    "mode": "pre-genesis",
    "ledger_classification_confirmed": true,
    "callable": true,
    "internal_journal_enabled": true,
    "ops_contact": "TBD",
    "escalation_contact": "treasury.escalation@absa.co.za",
    "signature": "<lick-signature>",
    "timestamp": "2025-12-29T00:00:00Z"
  }'
```

Expected Response:
```json
{
  "status": "BLOCKED",
  "reasonCodes": ["OPS_CONTACT_MISSING"],
  "requiredBankActions": ["Provide named Treasury Operations contact (not TBD)"]
}
```

### PRE-GENESIS Success

```bash
curl -X POST "https://<logic-app-url>/treasury/genesis/enforce" \
  -H "Content-Type: application/json" \
  -d '{
    "bank": "ABSA",
    "treasuryRef": "KORE-TREASURY-001",
    "operatingRef": "KORE-OPERATING-001",
    "settlementRef": "KORE-SETTLEMENT-001",
    "currency": "ZAR",
    "jurisdiction": "ZA",
    "mode": "pre-genesis",
    "ledger_classification_confirmed": true,
    "callable": true,
    "internal_journal_enabled": true,
    "ops_contact": "treasury.ops@absa.co.za",
    "escalation_contact": "treasury.escalation@absa.co.za",
    "signature": "<lick-signature>",
    "timestamp": "2025-12-29T00:00:00Z"
  }'
```

Expected Response:
```json
{
  "status": "PRE-GENESIS",
  "reasonCodes": ["CLASSIFICATION_VERIFIED", "OPS_CONTACT_VERIFIED", "ESCALATION_CONTACT_VERIFIED", "PRE_GENESIS_CHECKS_PASSED"]
}
```

### GENESIS Flow

```bash
curl -X POST "https://<logic-app-url>/treasury/genesis/enforce" \
  -H "Content-Type: application/json" \
  -d '{
    "bank": "ABSA",
    "treasuryRef": "KORE-TREASURY-001",
    "operatingRef": "KORE-OPERATING-001",
    "settlementRef": "KORE-SETTLEMENT-001",
    "currency": "ZAR",
    "jurisdiction": "ZA",
    "mode": "genesis",
    "ledger_classification_confirmed": true,
    "callable": true,
    "internal_journal_enabled": true,
    "ops_contact": "treasury.ops@absa.co.za",
    "escalation_contact": "treasury.escalation@absa.co.za",
    "testAmount": 100.00,
    "signature": "<lick-signature>",
    "timestamp": "2025-12-29T00:00:00Z"
  }'
```

Expected Response:
```json
{
  "status": "GENESIS_COMPLETE",
  "reasonCodes": ["CLASSIFICATION_VERIFIED", "OPS_CONTACT_VERIFIED", "ESCALATION_CONTACT_VERIFIED", "GENESIS_TESTS_PASSED"]
}
```

## Security

- No secrets hardcoded in workflow definition
- Secrets read from Azure Key Vault (`koreconfigsa`) via managed identity
- RBAC enforced for Logic App execution
- LICK signature validation required for all requests

## Integration

### KRPT Events

The Logic App emits KRPT events to the KoreNet Sentinel system:
- Event Type: `TREASURY_GENESIS_ENFORCEMENT`
- Emitted when: Bank is BLOCKED or GENESIS_COMPLETE

### Service Bus Queues

- `treasury-journals`: Treasury journal test requests
- `treasury-settlement-tests`: Settlement test requests
- `treasury-confirmations`: Confirmation responses

## Support

For issues or questions, contact Treasury Office at treasury@korecollective.co.za
