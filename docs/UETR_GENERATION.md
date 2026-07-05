# UETR Generation in KoreNet

## Overview

UETR (Unique End-to-End Transaction Reference) is a 32-character unique identifier used in SWIFT gpi (global payments innovation) and ISO 20022 messaging systems. This document describes the UETR generation functionality implemented in KoreNet.

## Format Specification

- **Length**: 32 characters
- **Character Set**: Hexadecimal (0-9, a-f)
- **Base**: UUIDv4 with hyphens removed
- **Example**: `550e8400e29b41d4a716446655440000`

## Database Support

The UETR generation functions are implemented for three database systems:

### 1. PostgreSQL

```sql
-- Generate a 32-character UETR
SELECT generate_uetr_32() AS uetr_32;

-- Example output:
-- 550e8400e29b41d4a716446655440000
```

**Requirements**: Requires the `pgcrypto` extension for `gen_random_uuid()`:

```sql
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
```

### 2. MySQL / MariaDB

```sql
-- Generate a 32-character UETR
SELECT generate_uetr_32_mysql() AS uetr_32;

-- Example output:
-- 550e8400e29b41d4a716446655440000
```

### 3. SQL Server

```sql
-- Generate a 32-character UETR
SELECT dbo.generate_uetr_32() AS uetr_32;

-- Example output:
-- 550e8400e29b41d4a716446655440000
```

## Functions

### Generation Functions

| Database | Function Name | Description |
|----------|---------------|-------------|
| PostgreSQL | `generate_uetr_32()` | Generates a 32-character UETR |
| MySQL/MariaDB | `generate_uetr_32_mysql()` | Generates a 32-character UETR |
| SQL Server | `dbo.generate_uetr_32()` | Generates a 32-character UETR |

### Validation Functions

| Database | Function Name | Description |
|----------|---------------|-------------|
| PostgreSQL | `validate_uetr(uetr_value)` | Returns TRUE if UETR is valid format |
| MySQL/MariaDB | `validate_uetr_mysql(uetr_value)` | Returns TRUE if UETR is valid format |
| SQL Server | `dbo.validate_uetr(uetr_value)` | Returns 1 if UETR is valid format |

## UETR Registry Table

The `uetr_registry` table provides an audit trail for all generated UETRs:

```sql
CREATE TABLE uetr_registry (
    id SERIAL PRIMARY KEY,
    uetr VARCHAR(32) NOT NULL UNIQUE,
    transaction_id VARCHAR(100),
    kore_id VARCHAR(34),
    message_type VARCHAR(10),
    amount DECIMAL(18,2),
    currency CHAR(3),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    metadata JSONB
);
```

### Indexes

- `idx_uetr_registry_uetr` - Fast lookup by UETR
- `idx_uetr_registry_transaction_id` - Fast lookup by transaction ID
- `idx_uetr_registry_kore_id` - Fast lookup by KoreID
- `idx_uetr_registry_created_at` - Fast lookup by creation date

## Stored Procedures

### register_uetr (PostgreSQL)

Generates a UETR and registers it in the registry in a single operation:

```sql
CALL register_uetr(
    'TXN-2025-001',                                      -- transaction_id
    '241024VT/01000000-0001-0001-0001-000000000001',   -- kore_id
    'MT103',                                             -- message_type
    1000000.00,                                          -- amount
    'USD',                                               -- currency
    'system',                                            -- created_by
    '{"originator": "KORE", "beneficiary": "BANK"}'::jsonb,  -- metadata
    NULL                                                 -- OUT parameter for UETR
);
```

## Usage Examples

### Generate Single UETR

```sql
-- PostgreSQL
SELECT generate_uetr_32();

-- MySQL/MariaDB
SELECT generate_uetr_32_mysql();

-- SQL Server
SELECT dbo.generate_uetr_32();
```

### Generate Multiple UETRs

```sql
-- PostgreSQL
SELECT generate_uetr_32() AS uetr FROM generate_series(1, 10);

-- MySQL/MariaDB
SELECT generate_uetr_32_mysql() AS uetr FROM 
    (SELECT 1 UNION SELECT 2 UNION SELECT 3 UNION SELECT 4 UNION SELECT 5) AS numbers;

-- SQL Server
SELECT dbo.generate_uetr_32() AS uetr FROM 
    (SELECT TOP 10 ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) AS n FROM sys.objects) AS numbers;
```

### Validate UETR Format

```sql
-- PostgreSQL
SELECT validate_uetr('550e8400e29b41d4a716446655440000');  -- Returns TRUE

-- MySQL/MariaDB
SELECT validate_uetr_mysql('550e8400e29b41d4a716446655440000');  -- Returns TRUE

-- SQL Server
SELECT dbo.validate_uetr('550e8400e29b41d4a716446655440000');  -- Returns 1
```

### Query UETR Registry

```sql
-- Find all UETRs for a specific transaction
SELECT * FROM uetr_registry WHERE transaction_id = 'TXN-2025-001';

-- Find all UETRs for a specific KoreID
SELECT * FROM uetr_registry WHERE kore_id = '241024VT/01000000-0001-0001-0001-000000000001';

-- Find all MT103 messages
SELECT * FROM uetr_registry WHERE message_type = 'MT103';

-- Find all UETRs created today
SELECT * FROM uetr_registry WHERE DATE(created_at) = CURRENT_DATE;
```

## Integration with KoreNet

### SWIFT MT103 Messages

When generating SWIFT MT103 messages, include the UETR in Block 3, Tag 108:

```
{3:{108:550e8400e29b41d4a716446655440000}}
```

### ISO 20022 Messages

Include the UETR in the `<UETRId>` element:

```xml
<UETRId>550e8400e29b41d4a716446655440000</UETRId>
```

### KoreID Integration

The UETR registry integrates with the KoreID system for full traceability. Each UETR can be linked to a KoreID (34-character format) for comprehensive transaction tracking.

## Storage Recommendations

- **Column Type**: `CHAR(32)` or `VARCHAR(32)`
- **Index**: Create index on UETR columns for fast lookups
- **Uniqueness**: Enforce UNIQUE constraint to prevent duplicates

```sql
ALTER TABLE your_table ADD COLUMN uetr VARCHAR(32) UNIQUE;
CREATE INDEX idx_your_table_uetr ON your_table(uetr);
```

## Key Points

1. ✅ The 32-character UETR is fully unique (UUIDv4 based)
2. ✅ Works for internal tracking and ISO 20022 messaging
3. ✅ Compatible with SWIFT gpi requirements
4. ✅ Validation functions ensure format compliance
5. ✅ Registry table provides complete audit trail
6. ✅ Integrates with KoreID system for full traceability
7. ✅ Supports PostgreSQL, MySQL/MariaDB, and SQL Server

## Migration Files

- **Fabric.Data**: `/Fabric.Data/Migrations/AddUETRGenerationFunctions.sql`
- **General DB**: `/db/migrations/002_add_uetr_generation_functions.sql`

## Testing

Run the test script to verify functionality:

```bash
psql -U korenet -d korenet_fabric -f test_uetr_generation.sql
```

## References

- [SWIFT gpi UETR Specification](https://www.swift.com/standards/gpi)
- [ISO 20022 Message Standards](https://www.iso20022.org/)
- [KoreNet KoreID Specification](./KOREID_SPECIFICATION.md)

## Support

For questions or issues with UETR generation, contact the KoreNet development team or refer to the main KoreNet documentation.
