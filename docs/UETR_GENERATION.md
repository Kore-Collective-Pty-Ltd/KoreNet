# UETR Generation in KoreNet

## Overview

UETR (Unique End-to-End Transaction Reference) is the unique identifier used to track a payment end-to-end across SWIFT gpi (global payments innovation) and ISO 20022 messaging systems. This document describes the database-side UETR generation helpers implemented in KoreNet and how they relate to the platform's canonical UETR model.

> ## ⚠️ Canonical Format Notice (read first)
>
> KoreNet uses **three distinct UETR representations**. Do not treat them as interchangeable:
>
> | Representation | Format | Where it is authoritative | Purpose |
> |---|---|---|---|
> | **Internal correlation UETR** | 36 chars, `[A-Za-z0-9]`, **no hyphens** | `korenet_infrastructure/treasury_clearing/uetr.py` (doctrine authority) | Internal end-to-end correlation key across the settlement state machine. |
> | **SWIFT wire UETR** | 36 chars, lowercase hyphenated **UUIDv4** (`xxxxxxxx-xxxx-4xxx-[89ab]xxx-xxxxxxxxxxxx`) | SWIFT gpi standard (external mandate) | The value that MUST appear on the wire in MT103 Block 3 Tag 108 and ISO 20022 `<UETR>`. |
> | **Legacy 32-hex UETR** | 32 chars, hex, no hyphens (UUIDv4 with hyphens stripped) | The `generate_uetr_32()` DB functions documented below | **Legacy / internal DB helper only.** NOT valid on the SWIFT wire. Do not use for new SWIFT/settlement flows. |
>
> The internal correlation UETR and the SWIFT wire UETR are **anchored** together (immutably, fail-closed) via
> `UetrRegistry.anchor_wire()` in `treasury_clearing/uetr.py`. The two coexist — there is no lossy conversion
> between them.
>
> **The 32-character stripped form below is NOT SWIFT-gpi compliant.** SWIFT gpi requires the hyphenated
> RFC 4122 v4 UUID (36 chars) in Tag 108. The `generate_uetr_32()` helpers remain only for legacy internal
> registry lookups and MUST NOT be placed on a SWIFT message.

## Format Specification (legacy 32-hex DB helper)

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

When generating SWIFT MT103 messages, the wire UETR in Block 3, Tag 108 MUST be the
hyphenated lowercase UUIDv4 (the **SWIFT wire UETR**), NOT the 32-hex legacy form:

```
{3:{108:550e8400-e29b-41d4-a716-446655440000}}
```

### ISO 20022 Messages

Include the wire UETR (hyphenated UUIDv4) in the `<UETR>` element:

```xml
<UETR>550e8400-e29b-41d4-a716-446655440000</UETR>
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

1. ✅ The 32-character DB helper UETR is fully unique (UUIDv4 based)
2. ✅ Suitable for internal registry lookups and audit indexing
3. ⚠️ **NOT** SWIFT-gpi wire compliant — the wire requires the 36-char hyphenated UUIDv4 (see Canonical Format Notice)
4. ✅ Validation functions ensure the legacy 32-hex format compliance
5. ✅ Registry table provides complete audit trail
6. ✅ Integrates with KoreID system for full traceability
7. ✅ Supports PostgreSQL, MySQL/MariaDB, and SQL Server
8. ➡️ For SWIFT/settlement flows, generate the internal correlation UETR via `treasury_clearing/uetr.py` and anchor the SWIFT wire UUIDv4 with `UetrRegistry.anchor_wire()`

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
