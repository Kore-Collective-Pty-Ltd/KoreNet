# OmniView Universal Visibility Pipeline

**Version:** 7777.7.77.7  
**Vendor:** Kore Collective Pty Ltd (Registration: 2020/118214/07)

## Overview

OmniView Universal Visibility is a comprehensive transaction visibility pipeline and always-on service for the KoreNet financial ecosystem. It ingests transactions from ALL available data sources, merges them into a single authoritative ledger view, and enforces that every completed/settled inflow is visible, dependable, available, and spendable.

## Architecture

The solution consists of five .NET 9 projects:

| Project | Description |
|---------|-------------|
| **OmniView.Core** | Core models, interfaces, merge logic, LICK enforcement, UV Engine |
| **OmniView.Ingestion** | Adapters for all data sources (databases, APIs, chains, gateways) |
| **OmniView.Job** | Batch job for processing transactions in a date range |
| **OmniView.Service** | Always-on background service for real-time processing |
| **OmniView.Reporting** | PDF report generation and CSV/JSON exports |

Additionally, Python helpers are provided in `python_helpers/` for analytics and advanced PDF generation.

## Data Sources

### Core Ledgers (PostgreSQL)

| Source | Config Key | Description |
|--------|------------|-------------|
| KoreLedger | `KoreNetSources:KoreLedger:Enabled` | Primary KoreNet ledger |
| CustomerLedger | `KoreNetSources:CustomerLedger:Enabled` | Retail/customer ledger |
| KoreVault | `KoreNetSources:KoreVault:Enabled` | Vault transactions |
| KoreChainIndex | `KoreNetSources:KoreChainIndex:Enabled` | On-chain indexer |
| KorePay | `KoreNetSources:KorePay:Enabled` | Payment orchestration |
| Audit | `KoreNetSources:Audit:Enabled` | Audit/logging database |

### Blockchain Indexers

| Chain | Config Key | Type |
|-------|------------|------|
| Bitcoin | `GenericChainIndexers:Indexers[0]:Enabled` | BitcoinNodeOrIndexAPI |
| Ethereum | `GenericChainIndexers:Indexers[1]:Enabled` | EthereumNodeOrIndexAPI |
| USDT/Tron | `GenericChainIndexers:Indexers[2]:Enabled` | TronUSDTIndexAPI |
| Polygon | `GenericChainIndexers:Indexers[3]:Enabled` | PolygonIndexAPI |
| BSC | `GenericChainIndexers:Indexers[4]:Enabled` | BscIndexAPI |
| Avalanche | `GenericChainIndexers:Indexers[5]:Enabled` | AvalancheIndexAPI |
| Arbitrum | `GenericChainIndexers:Indexers[6]:Enabled` | ArbitrumIndexAPI |

### Payment Gateways

| Gateway | Config Key | API Base URL |
|---------|------------|--------------|
| Paystack | `PaymentGateways:Paystack:Enabled` | https://api.paystack.co |
| Stripe (Medialaw) | `PaymentGateways:StripeMedialaw:Enabled` | https://api.stripe.com |
| Stripe (InfinitePower) | `PaymentGateways:StripeInfinitePower:Enabled` | https://api.stripe.com |
| PayPal | `PaymentGateways:PayPal:Enabled` | https://api.paypal.com |
| Ovex | `PaymentGateways:Ovex:Enabled` | https://api.ovex.io |
| Flutterwave | `PaymentGateways:Flutterwave:Enabled` | Configurable |
| Razorpay | `PaymentGateways:Razorpay:Enabled` | Configurable |
| Skrill | `PaymentGateways:Skrill:Enabled` | Configurable |
| Paytm | `PaymentGateways:Paytm:Enabled` | Configurable |
| Payeer | `PaymentGateways:Payeer:Enabled` | Configurable |
| Perfect Money | `PaymentGateways:PerfectMoney:Enabled` | Configurable |
| Wise | `PaymentGateways:Wise:Enabled` | Configurable |
| Revolut | `PaymentGateways:Revolut:Enabled` | Configurable |

### Messaging Stores

| Store | Config Key | Message Types |
|-------|------------|---------------|
| SWIFT | `MessagingStores:Swift:Enabled` | MT103, MT910, MT199, MT202, MT202COV |
| ISO 20022 | `MessagingStores:Iso20022:Enabled` | pacs.008, pacs.009, camt.053, camt.054 |

### Bank Core APIs

| Bank | Config Key | Auth Type |
|------|------------|-----------|
| FNB | `BankSources:Banks[0]:Enabled` | OAuth2 |
| ABSA | `BankSources:Banks[1]:Enabled` | OAuth2 |
| JPMorgan | `BankSources:Banks[2]:Enabled` | Certificate |
| HSBC | `BankSources:Banks[3]:Enabled` | OAuth2 |
| Bank of America | `BankSources:Banks[4]:Enabled` | OAuth2 |
| Standard Bank | `BankSources:Banks[5]:Enabled` | OAuth2 |
| Nedbank | `BankSources:Banks[6]:Enabled` | OAuth2 |
| Capitec | `BankSources:Banks[7]:Enabled` | OAuth2 |
| Investec | `BankSources:Banks[8]:Enabled` | OAuth2 |
| Discovery | `BankSources:Banks[9]:Enabled` | OAuth2 |
| Barclays | `BankSources:Banks[10]:Enabled` | OAuth2 |
| Deutsche | `BankSources:Banks[11]:Enabled` | OAuth2 |
| Emirates NBD | `BankSources:Banks[12]:Enabled` | OAuth2 |
| Emirates Islamic | `BankSources:Banks[13]:Enabled` | OAuth2 |
| Wells Fargo | `BankSources:Banks[14]:Enabled` | OAuth2 |
| Citibank | `BankSources:Banks[15]:Enabled` | OAuth2 |

### Card Processors

| Processor | Config Key |
|-----------|------------|
| Visa | `CardProcessors:Processors[0]:Enabled` |
| Mastercard | `CardProcessors:Processors[1]:Enabled` |
| Amex | `CardProcessors:Processors[2]:Enabled` |
| Discover | `CardProcessors:Processors[3]:Enabled` |
| UnionPay | `CardProcessors:Processors[4]:Enabled` |

### Service Bus Topics

The following Azure Service Bus topics are monitored:

- `transactions.core` - Core ledger transactions
- `transactions.bank` - Bank-side transactions
- `transactions.vault` - Vault transactions
- `transactions.chain` - Blockchain transactions
- `transactions.card` - Card transactions
- `transactions.gateway` - Payment gateway transactions
- `krpt.triggers` - KRPT trigger events
- `uv.events` - UV Engine events

## LICK (Liquidity Infrastructure Cryptographic Keystore)

Three LICK levels are supported:

| Level | Config Key | Purpose |
|-------|------------|---------|
| Sovereign | `Lick:Sovereign:Enabled` | High-authority corrections |
| Standard | `Lick:Standard:Enabled` | Normal internal postings |
| Universal | `Lick:Universal:Enabled` | Cross-system assertions |

## UV Engine

The UV Engine broadcasts transactions to 6 target systems:

- KoreNetwork
- KorePulse
- KoreGuard
- KoreRouter
- KoreSettlement
- MasterVault

## Visibility States

Transactions progress through these visibility states:

1. **NotVisible** (0) - Transaction not yet visible
2. **Visible** (1) - Transaction visible to customer
3. **Dependable** (2) - Transaction can be depended upon
4. **Available** (3) - Funds available for use
5. **Spendable** (4) - Funds fully spendable

## Running the Batch Job

```bash
# Build the solution
dotnet build OmniView.sln -c Release

# Run with default date range
dotnet run --project OmniView.Job/OmniView.Job.csproj

# Run with custom date range
dotnet run --project OmniView.Job/OmniView.Job.csproj -- \
  --date-from "2024-01-01T00:00:00Z" \
  --date-to "2025-12-31T23:59:59Z"
```

## Running the Always-On Service

```bash
# Run directly
dotnet run --project OmniView.Service/OmniView.Service.csproj

# Or via Docker
docker build -f Dockerfile.service -t omniview-service:7777.7.77.7 .
docker run -d --name omniview-service \
  -v /data/omniview:/data/omniview \
  -e OmniView__KoreNetSources__ServiceBus__ConnectionString="..." \
  omniview-service:7777.7.77.7
```

## Docker Images

Two Docker images are provided:

| Image | Dockerfile | Purpose |
|-------|------------|---------|
| omniview-job | Dockerfile.job | Batch processing |
| omniview-service | Dockerfile.service | Always-on service |

Build commands:

```bash
# Build job image
docker build -f Dockerfile.job -t korenetsacr.azurecr.io/korenet/omniview-job:7777.7.77.7 .

# Build service image
docker build -f Dockerfile.service -t korenetsacr.azurecr.io/korenet/omniview-service:7777.7.77.7 .

# Push to ACR
az acr login --name korenetsacr
docker push korenetsacr.azurecr.io/korenet/omniview-job:7777.7.77.7
docker push korenetsacr.azurecr.io/korenet/omniview-service:7777.7.77.7
```

## Kubernetes Deployment

Deploy using Helm:

```bash
# Deploy to AKS
helm upgrade --install omniview ./helm/omniview-service \
  --namespace default \
  --set image.tag=7777.7.77.7 \
  --set config.omniview.lick.sovereign.apiKey=$LICK_SOVEREIGN_API_KEY \
  --set config.omniview.lick.standard.apiKey=$LICK_STANDARD_API_KEY \
  --set config.omniview.lick.universal.apiKey=$LICK_UNIVERSAL_API_KEY \
  --set config.omniview.uvEngine.apiKey=$UV_ENGINE_API_KEY
```

## Configuration

Configuration is loaded from `appsettings.json` and environment variables. Environment variables use the `__` separator for nested properties:

```bash
# Example environment variables
export OmniView__DateRange__DateFrom="2024-01-01T00:00:00Z"
export OmniView__DateRange__DateTo="2025-12-31T23:59:59Z"
export OmniView__KoreNetSources__KoreLedger__ConnectionString="Host=...;Database=KoreLedger;..."
export OmniView__Lick__Sovereign__ApiKey="..."
```

## Enabling/Disabling Data Sources

Each data source can be enabled or disabled via configuration:

```json
{
  "OmniView": {
    "KoreNetSources": {
      "KoreLedger": {
        "Enabled": true,
        "ConnectionString": "..."
      }
    },
    "PaymentGateways": {
      "Paystack": {
        "Enabled": false
      }
    }
  }
}
```

Or via environment variables:

```bash
export OmniView__KoreNetSources__KoreLedger__Enabled=true
export OmniView__PaymentGateways__Paystack__Enabled=false
```

## Output Files

The pipeline generates the following outputs:

| Output | Location | Format |
|--------|----------|--------|
| Per-account PDF reports | `/data/omniview/reports/` | PDF |
| Master consolidated PDF | `/data/omniview/reports/` | PDF |
| Transaction exports | `/data/omniview/exports/` | CSV, JSON |
| Logs | `/data/omniview/logs/` | Text |

## PDF Report Sections

Each KIP Report Pack contains 8 sections:

1. **Transaction Core** - UETR, TRN, KoreID, amount, status
2. **Messaging Evidence** - MT103, PACS.008 content
3. **Vault Evidence** - Vault IDs, escrow addresses
4. **Compliance & Approvals** - AML, KYC, sanctions checks
5. **Ledger & Notifications** - GL entries, release codes
6. **Traces** - Deep Ledger, Hummingbird, SniffSniff traces
7. **Confirmations** - Payment confirmation, remittance advice
8. **Assurance & Anchors** - LICK signatures, blockchain anchors

## Digital Notarization

All release notes and notarized documents are signed by four signatories:

- BW Maiden
- Governor
- Kore Society Sovereign DAO Cooperative
- General Benjii

## Python Helpers

Python helpers are available for advanced analytics:

```bash
# Install dependencies
cd python_helpers
pip install -r requirements.txt

# Run analytics CLI
python omniview_analytics.py --action summary --date-from 2024-01-01 --date-to 2025-12-31

# Generate KIP Report Pack
python pdf_generator.py --transaction-id TX123 --amount 1000000 --currency USD --output report.pdf
```

## Health Checks

The service exposes health check endpoints:

- `/health` - Overall health status
- `/health/ready` - Readiness probe

## Compliance

The pipeline enforces compliance with:

- Basel III capital requirements
- FATF Travel Rule for cross-border transparency
- OFAC sanctions screening
- KYC/AML verification

## Risk Assessment

For SWIFT MT103 confirmations:

- **Domestic**: Beneficiaries located in South Africa
- **International**: All non-South African beneficiaries

## Support

For support, contact: devops@korenet.cloud

---

**Kore Collective Pty Ltd**  
Registration: 2020/118214/07
