# Blockchain ↔ SWIFT Integration Platform

This module provides the core components for integrating blockchain transactions with SWIFT banking networks through ISO20022 messaging standards.

## Components

### 1. TXID ↔ UETR Mapping System (`txid_uetr_mapper.py`)

Maps blockchain transaction IDs (TXID) to SWIFT Unique End-to-End Transaction References (UETR) and embeds them in ISO20022 pacs.008 messages.

**Features:**
- Deterministic UETR generation from TXID
- Bidirectional mapping storage
- Audit logging
- ISO20022 pacs.008 message embedding
- Mapping validation

**Example:**
```python
from bridge_integration import TXIDUETRMapper

mapper = TXIDUETRMapper()

# Generate UETR from TXID
txid = "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456"
uetr = mapper.generate_uetr(txid)

# Embed in ISO20022 message
iso_message = mapper.embed_in_iso20022(txid, uetr)

# Validate mapping
is_valid = mapper.validate_mapping(txid, uetr)
```

### 2. JSON → ISO20022 Mapping System (`json_iso_mapper.py`)

Transforms JSON input data to ISO20022 format using configurable mapping rules.

**Features:**
- Schema-based validation
- Configurable field transformations
- Nested value mapping
- Audit trail logging
- Support for custom bridge types

**Configuration:**
Mapping rules are defined in `bridge_map.json`:
- Field mappings from JSON to ISO20022 paths
- Transformation templates
- Validation rules (TXID format, UETR format, amount constraints)

**Example:**
```python
from bridge_integration import JSONToISO20022Mapper

mapper = JSONToISO20022Mapper('bridge_map.json')

json_input = {
    "txid": "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456",
    "uetr": "12345678-1234-1234-1234-123456789abc",
    "sender": "Blockchain_Wallet_ABC123",
    "receiver": "SWIFT_Bank_XYZ789",
    "amount": "1.5",
    "currency": "BTC",
    "bridge_type": "CROSS_BORDER"
}

iso_result = mapper.transform_json_to_iso(json_input)
```

### 3. Bridge Relay Node Monitoring (`bridge_relay_monitor.py`)

Monitors the health and performance of bridge relay services.

**Features:**
- Health checks for multiple services
- Polling activity verification
- Performance metrics collection
- Comprehensive reporting
- Configurable endpoints and intervals

**Configuration:**
Service endpoints and polling intervals are defined in `bridge_config.json`:
- Bitcoin node health endpoint
- KoreRouter health endpoint
- Bridge relay daemon health endpoint

**Example:**
```python
from bridge_integration import BridgeRelayMonitor

monitor = BridgeRelayMonitor('bridge_config.json')

# Monitor all services
monitor.monitor_services()

# Check polling activity
polling_status = monitor.check_polling_activity()

# Generate comprehensive report
report = monitor.generate_monitoring_report()
```

## Installation

The module is part of the KoreBridge.Module package. No additional installation is required if you have the KoreNet repository.

## Testing

Run the test suite:
```bash
cd KoreBridge.Module/bridge_integration
python3 -m pytest tests/ -v
```

Run individual tests:
```bash
python3 -m pytest tests/test_txid_uetr_mapper.py -v
python3 -m pytest tests/test_json_iso_mapper.py -v
python3 -m pytest tests/test_bridge_relay_monitor.py -v
```

## Command-Line Testing

Each component includes built-in test functions:

```bash
# Test TXID-UETR mapper
python3 txid_uetr_mapper.py

# Test JSON-ISO mapper
python3 json_iso_mapper.py

# Test bridge relay monitor
python3 bridge_relay_monitor.py
```

## Configuration Files

### bridge_map.json
Defines the mapping schema for JSON to ISO20022 transformation:
- Field mappings (txid, uetr, sender, receiver, amount, currency, bridge_type)
- Transformation templates
- Validation rules

### bridge_config.json
Defines the bridge relay services configuration:
- Service health endpoints
- Polling intervals

## Architecture

The integration platform follows a layered architecture:

```
┌─────────────────────────────────────────────┐
│     Blockchain Transactions (TXID)          │
└─────────────────┬───────────────────────────┘
                  │
        ┌─────────▼──────────┐
        │  TXID-UETR Mapper  │
        └─────────┬──────────┘
                  │
        ┌─────────▼──────────┐
        │ JSON-ISO Mapper    │
        └─────────┬──────────┘
                  │
        ┌─────────▼──────────┐
        │ ISO20022 Messages  │
        └─────────┬──────────┘
                  │
┌─────────────────▼───────────────────────────┐
│     SWIFT Banking Network                   │
└─────────────────────────────────────────────┘

         Monitored by
┌─────────────────────────────────────────────┐
│     Bridge Relay Monitor                    │
└─────────────────────────────────────────────┘
```

## Security

- All mappings are logged for audit purposes
- TXID format validation (64 hexadecimal characters)
- UETR format validation (UUID-like format)
- Amount validation (must be positive)
- Timestamp tracking for all operations

## ISO20022 Compliance

The module generates ISO20022 pacs.008 (FIToFICustomerCreditTransfer) messages with:
- Message header (MsgId, CreDtTm, NbOfTxs)
- Payment identification (EndToEndId with TXID, TxId with UETR)
- Payment type information
- Amount and currency
- Debtor and creditor information

## Version

Version 1.0.0
