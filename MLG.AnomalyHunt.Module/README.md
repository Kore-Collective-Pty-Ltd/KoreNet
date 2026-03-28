# MLG Banking Anomaly Hunt Module

Production-grade system for detecting and documenting banking anomalies across Media Law Group accounts.

## Version

7777.7.7

## Overview

This module detects and documents instances where:

**Scenario A (IOLTA Limbo / Bank-Held Block):** Bank held funds "in limbo" destined for/through lawyer trust (IOLTA) such that settlement/tender could not occur.

**Scenario B (Silent Credit → Reject):** Bank credited funds (posted OR internal/provisional/suspense), then rejected/reversed WITHOUT notifying the lawyer/beneficiary of either the credit or the rejection.

## Features

- **ETL Pipeline**: Ingests bank statements (CSV/PDF), SWIFT gpi events, Fedwire messages, ACH/NACHA files, and KoreNet internal events
- **Correlation Engine**: Links transactions by UETR, IMAD/OMAD, ACH trace, SEPA E2E ID, and fuzzy matching with confidence scoring
- **Detection Rules**: Two explicit detectors with testable conditions for each scenario
- **Evidence Pack Generator**: Bank-grade evidence packs with LICK/UV/Omnivision signatures
- **CLI Commands**: `ingest`, `detect`, `build-case-packs`, `export-index`
- **Dashboard**: Console and HTML dashboard for case index visualization

## Banks Covered

- ABSA Bank (South Africa)
- First National Bank (South Africa)
- Capitec Bank (South Africa)
- Bank of America (United States)
- Circle One Credit Union (United States)

## Installation

### Prerequisites

- .NET 9 SDK
- PostgreSQL 14+ (or use in-memory database for testing)
- Azure Key Vault access (for LICK key management in production)

### Build

```bash
cd MLG.AnomalyHunt.Module
dotnet restore
dotnet build
```

### Database Migration

```bash
dotnet ef database update
```

Or use in-memory database by setting `UseInMemoryDatabase=true` in appsettings.json.

## CLI Commands

### Ingest Data

```bash
# Ingest CSV bank statement
dotnet run -- ingest --bank ABSA --path /data/statements/absa_202512.csv --source-type CSV

# Ingest SWIFT gpi events
dotnet run -- ingest --bank FNB --path /data/swift/gpi_events.json --source-type SWIFT_GPI

# Ingest Fedwire messages
dotnet run -- ingest --bank BOA --path /data/fedwire/messages.json --source-type FEDWIRE

# Ingest ACH/NACHA files
dotnet run -- ingest --bank CIRCLE_ONE --path /data/ach/returns.json --source-type ACH

# Ingest KoreNet events
dotnet run -- ingest --bank ABSA --path /data/korenet/events.json --source-type KORENET
```

### Run Detection

```bash
# Detect anomalies in time window
dotnet run -- detect --window 2024-01-01..2026-01-09

# Filter by bank
dotnet run -- detect --window 2024-01-01..2026-01-09 --bank ABSA

# Filter by scenario
dotnet run -- detect --window 2024-01-01..2026-01-09 --scenario IOLTA_LIMBO
```

### Build Evidence Packs

```bash
# Build packs for all detected cases
dotnet run -- build-case-packs

# Build pack for specific case
dotnet run -- build-case-packs --case-id MLG-ABSA-20260109-abc123

# Force rebuild existing packs
dotnet run -- build-case-packs --force
```

### Export Case Index

```bash
# Export to CSV
dotnet run -- export-index --output case_index.csv

# Filter by date range
dotnet run -- export-index --output case_index.csv --window-start 2025-01-01 --window-end 2026-01-09

# Filter by minimum severity
dotnet run -- export-index --output case_index.csv --min-severity 4
```

## Detection Rules

### Scenario A: IOLTA Limbo / Bank-Held Block

Flags a case when ALL conditions are true:

1. **C1**: Transaction intended destination is IOLTA/trust OR clearly designated for settlement/tender
2. **C2**: Custody indicators exist (credit event, gpi milestone, or bank internal event)
3. **C3**: Settlement could not proceed (no posted credit within threshold, funds held, or debit/return without final posting)
4. **C4**: Missing or delayed notification to lawyer/trust holder beyond SLA threshold

### Scenario B: Silent Credit → Reject (No Notice)

Flags a case when ALL conditions are true:

1. **C1**: Credit indicator exists at time T1 (posted/provisional/suspense/gpi_received)
2. **C2**: Rejection/reversal/return exists at time T2 where T2 > T1
3. **C3**: NO matching notification evidence of credit notice AND/OR rejection notice within SLA windows
4. **C4**: Ledger/statement shows transient credit, debit reversal without prior visible credit, or gpi credited then returned

## Configuration

### Detection Thresholds

| Parameter | Default | Description |
|-----------|---------|-------------|
| SLA_CREDIT_NOTICE_HOURS | 24 | Maximum hours for credit notification |
| SLA_REJECT_NOTICE_HOURS | 24 | Maximum hours for rejection notification |
| LIMBO_HOLD_HOURS | 12 | Threshold for limbo hold detection |

### Correlation Settings

| Parameter | Default | Description |
|-----------|---------|-------------|
| AmountTolerancePercent | 0.5% | Tolerance for fuzzy amount matching |
| DateToleranceDays | 3 | Tolerance for fuzzy date matching |
| FuzzyMatchConfidenceThreshold | 0.7 | Minimum confidence for fuzzy matches |

## Evidence Pack Structure

Each case generates an evidence pack in `/cases/{bank}/{yyyy}/{mm}/{case_id}/`:

```
case_id/
├── case_summary.json       # Machine-readable case summary
├── case_summary.pdf        # Human-readable case summary
├── timeline_annex.json     # Ordered events with sources and hashes
├── bank_ask.json           # Questions for bank confirmation
├── evidence_bundle.json    # Artifact hashes and storage pointers
├── manifest.json           # Pack manifest with combined hash
└── evidence_pack_signed.json  # Complete pack with LICK/UV/Omnivision signatures
```

## Security

### LICK Signing

All evidence artifacts are signed with 17 LICK variants:
- any, uv, omniView, omegaCelestial, omegaUltraPrimeInfinity
- universal, sovereign, military, passport, symbolic
- koreOrchestrator, genesis, celestial, quantum, transcendent, apex, grandmaster

### UV Verification

All LICK signatures are verified with 9 UV variants:
- standard, enhanced, sovereign, military, omniversal
- universal, realTime, deepTrace, crossLayer

### Omnivision Tracing

Immutable audit trail linking every artifact and event in a hash chain.

## Severity Levels

| Level | Label | Description |
|-------|-------|-------------|
| 5 | CRITICAL | Credit exists + reject exists + no notice (Scenario B) |
| 4 | HIGH | Custody indicators + limbo > threshold (Scenario A) |
| 3 | MEDIUM | Partial indicators, needs review |
| 2 | LOW | Minor anomalies |
| 1 | INFO | Informational only |

## Testing

```bash
# Run unit tests
dotnet test

# Generate synthetic fixtures
dotnet run -- generate-fixtures --output /data/test_fixtures
```

## Deployment

### Helm Chart

```bash
helm install mlg-anomaly-hunt ./helm/mlg-anomaly-hunt \
  --set image.tag=7777.7.7 \
  --set database.connectionString="Host=postgres;Database=mlg_anomaly_hunt;..."
```

### Environment Variables

| Variable | Description |
|----------|-------------|
| MLG_DATABASE_CONNECTION_STRING | PostgreSQL connection string |
| MLG_USE_IN_MEMORY_DB | Use in-memory database (true/false) |
| AZURE_KEY_VAULT_URL | Azure Key Vault URL for LICK keys |
| KORE_LICK_HMAC_KEY | Default LICK HMAC key |
| KOREPULSE_URL | KorePulse event service URL |
| OMNIVISION_URL | Omnivision event service URL |

## License

Proprietary - Kore Collective Pty Ltd

## Support

Contact: compliance@korechain.cloud
