# Historical Deal Data Import Guide

This guide explains how to import historical deal data into the KoreNet system for processing by the global deal realignment script.

## Overview

The `import_historical_deals.py` script imports historical transaction data from CSV or JSON files into the KoreNet Fabric.Data database. It performs idempotent upserts to avoid duplicates and validates all data before importing.

## Prerequisites

1. **Database Access**: Connection string to the production KoreNet database
2. **Python Dependencies**:
   - For SQL Server: `pip install pyodbc`
   - For PostgreSQL: `pip install psycopg2-binary`
3. **Historical Data**: CSV or JSON files containing deal records

## Input Data Format

### CSV Format

```csv
TransferId,FromVaultId,ToRecipientCode,Amount,Currency,TransferType,Status,ProviderReference,CreatedAt,CompletedAt
TXN-001,VAULT-001,RCP-001,1000.00,USD,SWIFT,completed,REF-001,2025-01-01T00:00:00Z,2025-01-01T01:00:00Z
TXN-002,VAULT-002,RCP-002,2500.00,EUR,SEPA,completed,REF-002,2025-01-02T00:00:00Z,2025-01-02T01:00:00Z
```

### JSON Format

```json
[
  {
    "transfer_id": "TXN-001",
    "from_vault_id": "VAULT-001",
    "to_recipient_code": "RCP-001",
    "amount": 1000.00,
    "currency": "USD",
    "transfer_type": "SWIFT",
    "status": "completed",
    "provider_reference": "REF-001",
    "created_at": "2025-01-01T00:00:00Z",
    "completed_at": "2025-01-01T01:00:00Z"
  }
]
```

### Required Fields

- `transfer_id` (string, max 50 chars): Unique transaction identifier
- `from_vault_id` (string, max 50 chars): Source vault ID
- `to_recipient_code` (string, max 50 chars): Recipient code
- `amount` (decimal): Transaction amount (must be > 0)
- `currency` (string): Currency code (USD, EUR, GBP, ZAR, AED, USDT, USDC, BTC, ETH, BNB, SOL)
- `transfer_type` (string, max 50 chars): Transfer type (e.g., SWIFT, SEPA, WIRE)
- `status` (string, max 50 chars): Transaction status (e.g., completed, processing, failed)
- `created_at` (ISO 8601 datetime): Transaction creation timestamp

### Optional Fields

- `provider_reference` (string, max 200 chars): External provider reference
- `completed_at` (ISO 8601 datetime): Transaction completion timestamp
- `uetr` (string): Universal End-to-End Transaction Reference
- `trn` (string): Transaction Reference Number

## Usage

### Basic Import (CSV)

```bash
python3 import_historical_deals.py \
  --input /path/to/deals.csv \
  --format csv \
  --connection-string "Server=tcp:korenet.database.windows.net,1433;Database=KoreNetDB;User ID=admin;Password=xxx;Encrypt=yes;" \
  --db-type sqlserver
```

### Basic Import (JSON)

```bash
python3 import_historical_deals.py \
  --input /path/to/deals.json \
  --format json \
  --connection-string "host=korenet.postgres.database.azure.com port=5432 dbname=korenetdb user=admin password=xxx sslmode=require" \
  --db-type postgres
```

### Dry Run (Validation Only)

```bash
python3 import_historical_deals.py \
  --input /path/to/deals.csv \
  --format csv \
  --connection-string "Server=..." \
  --dry-run
```

## Import Process

1. **Validation**: Each record is validated for:
   - Required fields presence
   - Valid currency codes
   - Positive amounts
   - Valid date formats

2. **Idempotent Upsert**: 
   - Checks if `TransferId` already exists
   - Updates existing records
   - Inserts new records
   - Avoids duplicates

3. **Statistics**: Reports:
   - Total records processed
   - Records inserted
   - Records updated
   - Records skipped (validation failures)
   - Errors encountered

## After Import

Once historical data is imported, run the global deal realignment script to process the deals:

```bash
cd /home/ubuntu/repos/KoreNet
python3 global_deal_realignment.py
```

The realignment script will:
1. Ingest deals from the database (including imported historical data)
2. Reconstruct end-to-end lineage
3. Correct discrepancies
4. Update customer-visible state
5. Broadcast to Universal Ledger Layer
6. Generate comprehensive output reports

## Data Sources

Historical deal data can be sourced from:

1. **Database Exports**: SQL dumps or CSV exports from legacy systems
2. **Cosmos DB Backups**: JSON exports from Azure Cosmos DB
3. **EventHub Archives**: Captured events from Sahara/RRR EventHub feeds
4. **External Provider APIs**:
   - Wise API: Transaction history
   - Stripe API: Payment intents and transfers
   - FNB API: Banking transactions
   - Investec API: Account transactions
   - Emirates Islamic API: Banking records
   - Paystack API: Payment records
   - Ovex API: Crypto exchange transactions

## Troubleshooting

### Connection Errors

- Verify database connection string
- Check firewall rules allow your IP
- Ensure database credentials are correct

### Validation Errors

- Check CSV/JSON format matches expected schema
- Verify all required fields are present
- Ensure currency codes are valid
- Confirm amounts are positive decimals
- Validate date formats are ISO 8601

### Import Errors

- Check database table exists: `TreasuryTransfers`
- Verify database user has INSERT/UPDATE permissions
- Ensure foreign key constraints are satisfied (vault IDs must exist)

## Database Schema

The import script writes to the `TreasuryTransfers` table:

```sql
CREATE TABLE TreasuryTransfers (
    TransferId NVARCHAR(50) PRIMARY KEY,
    FromVaultId NVARCHAR(50) NOT NULL,
    ToRecipientCode NVARCHAR(50) NOT NULL,
    Amount DECIMAL(18,2) NOT NULL,
    Currency NVARCHAR(10) NOT NULL,
    TransferType NVARCHAR(50) NOT NULL,
    Status NVARCHAR(50) NOT NULL DEFAULT 'processing',
    ProviderReference NVARCHAR(200),
    CreatedAt DATETIME2 NOT NULL,
    CompletedAt DATETIME2,
    -- Additional fields...
);
```

## Support

For issues or questions:
1. Check the import script logs for detailed error messages
2. Verify input data format matches expected schema
3. Test with `--dry-run` flag first
4. Review the global deal realignment documentation: `GLOBAL_DEAL_REALIGNMENT.md`
