# korechain.cloud + KoreConex $225M Joint Acquisition Surety Bond

## Overview

This is a comprehensive, production-grade surety bond system for the joint acquisition of korechain.cloud and KoreConex platforms. The bond provides $225M in coverage with callable terms, 200% Lloyd's payout enforcement, and complete KoreNet integration.

## Features

### Core Bond Functionality
- **Bond Amount**: $225,000,000 USD
- **Callable Window**: 90 days from issuance
- **Payout Multiplier**: 2.0x (200% enforcement through Lloyd's)
- **Maximum Payout**: $450,000,000 USD

### Callable Terms
- **Attorneys can draw immediately** from both sides
- **Purchase Agreement Execution**: If executed within 90 days → 200% payout through Lloyd's
- **90-Day Lapse**: If no agreement → Fallback payout callable by either side

### Platform Access Provisioning
- **korechain.cloud**: Full operational access during 90-day window
- **KoreConex**: Full operational access during 90-day window
- **Features Enabled**:
  - Settlement operations
  - Ledger reconciliation
  - Live operations under real conditions
  - Fund management

### Insurance & Claims
- **Lloyd's of London Integration**: Production insurance policy with 200% coverage
- **Claim Submission**: Attorneys submit via bonded channel with LICK signature validation
- **Automated Payout**: Lloyd's processes claims automatically upon validation
- **Document Requirements**: Purchase agreement or lapse notice with KoreChain notarization

### Monitoring & Governance
- **KoreVault Tracking**: Real-time callable status and fund tracking
- **Sentinel Triggers**: Automated alerts for claims, expiry, and misuse
- **Cosmos DB Mirroring**: Transaction state mirrored to Cosmos DB every 30 seconds
- **KoreLedger Sync**: Synchronized with KoreLedger every 60 seconds
- **AML/KYC Screening**: Enhanced due diligence for all disbursements

### Security & Compliance
- **LICK Signature Validation**: HMAC-SHA256 authentication for attorney submissions
- **KoreChain Notarization**: All claims anchored to KoreChain blockchain
- **Multi-Signature Authorization**: Requires multiple authorized signers
- **AML/KYC Providers**: Chainalysis, Elliptic, ComplyAdvantage (15-second intervals)

## Architecture

### Components

1. **AcquisitionSuretyBondService**: Core bond management and claim processing
2. **AcquisitionBondPdfService**: Comprehensive PDF generation with KIP Report Packs
3. **AcquisitionBondController**: REST API endpoints for bond operations
4. **Azure Infrastructure**: Cosmos DB, Storage, Service Bus, Application Insights
5. **Helm Charts**: Kubernetes deployment with ingress, autoscaling, and monitoring

### Technology Stack

- **.NET 9.0**: Core application framework
- **ASP.NET Core**: REST API and gRPC services
- **QuestPDF**: Comprehensive PDF generation
- **Azure Cosmos DB**: Transaction state mirroring
- **Azure Storage**: Bond document storage
- **Azure Service Bus**: Sentinel alert queues
- **Kubernetes**: Container orchestration on AKS
- **Helm**: Deployment management

## API Endpoints

### Bond Management

#### Create Acquisition Bond
```http
POST /api/v1/acquisition-bond/create
Content-Type: application/json
Authorization: Bearer {JWT}

{
  "beneficiaryName": "KoreNet Acquisition Entity",
  "counterpartyName": "korechain.cloud + KoreConex Joint Venture",
  "bondAmount": 225000000,
  "currency": "USD",
  "callableWindowDays": 90,
  "payoutMultiplier": 2.0,
  "attorneyEmails": [
    "buyer-attorney@lawfirm.com",
    "seller-attorney@lawfirm.com"
  ],
  "enableLloydsInsurance": true,
  "enablePlatformAccess": true,
  "enableKoreChainNotarization": true,
  "enableLickSignatureValidation": true,
  "enableKoreVaultTracking": true,
  "enableSentinelMonitoring": true,
  "enableCosmosDbMirroring": true,
  "enableKoreLedgerSync": true,
  "enableKoreIdAmlKyc": true
}
```

#### Submit Bond Claim
```http
POST /api/v1/acquisition-bond/{bondId}/claim
Content-Type: application/json
Authorization: Bearer {JWT}
X-LICK-Signature: {HMAC-SHA256}

{
  "claimType": "purchase_agreement_executed",
  "attorneyEmail": "attorney@lawfirm.com",
  "attorneyFirm": "Law Firm LLP",
  "lickSignature": "{HMAC-SHA256-signature}",
  "purchaseAgreementDocumentHash": "{SHA256-hash}",
  "supportingDocuments": "{base64-encoded-pdf}"
}
```

#### Get Bond Status
```http
GET /api/v1/acquisition-bond/{bondId}/status
Authorization: Bearer {JWT}
```

#### Get Bond Certificate PDF
```http
GET /api/v1/acquisition-bond/{bondId}/certificate/pdf
Authorization: Bearer {JWT}
```

#### Get Lloyd's Policy PDF
```http
GET /api/v1/acquisition-bond/{bondId}/lloyds-policy/pdf
Authorization: Bearer {JWT}
```

#### Get Comprehensive KIP Report Pack
```http
GET /api/v1/acquisition-bond/{bondId}/comprehensive-documentation/pdf
Authorization: Bearer {JWT}
```

### Monitoring & Sync

#### Sync to Cosmos DB
```http
POST /api/v1/acquisition-bond/{bondId}/sync/cosmosdb
Authorization: Bearer {JWT}
```

#### Sync to KoreLedger
```http
POST /api/v1/acquisition-bond/{bondId}/sync/koreledger
Authorization: Bearer {JWT}
```

#### Perform AML/KYC Screening
```http
POST /api/v1/acquisition-bond/{bondId}/aml-kyc-screening
Content-Type: application/json
Authorization: Bearer {JWT}

{
  "recipientInfo": "Recipient details for screening"
}
```

## Deployment

### Prerequisites

- Azure CLI installed and authenticated
- kubectl configured for AKS cluster
- Helm 3.x installed
- Docker installed for building images
- Access to korenetsacr Azure Container Registry
- Access to koreconfigsa Azure Key Vault

### Quick Deployment

```bash
# Make deployment script executable
chmod +x deploy_acquisition_bond.sh

# Run deployment
./deploy_acquisition_bond.sh
```

### Manual Deployment Steps

1. **Deploy Azure Infrastructure**
```bash
az deployment group create \
  --resource-group korenetprod \
  --template-file Infrastructure/bicep/acquisition-bond-infrastructure.bicep \
  --parameters location=eastus environment=production
```

2. **Build and Push Docker Image**
```bash
# Login to ACR
az acr login --name korenetsacr

# Build image
docker build -f KoreNet.API/Dockerfile.AcquisitionBond \
  -t korenetsacr.azurecr.io/acquisition-bond:7.7.7 .

# Push image
docker push korenetsacr.azurecr.io/acquisition-bond:7.7.7
```

3. **Deploy with Helm**
```bash
# Get AKS credentials
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing

# Deploy
helm upgrade --install acquisition-bond \
  ./Infrastructure/helm/korenet-umbrella/charts/acquisition-bond \
  --namespace default \
  --set image.tag=7.7.7 \
  --wait --timeout 10m
```

### Service Endpoints

After deployment, the service will be available at:

- **REST API**: https://acquisition-bond.korenet.cloud
- **gRPC API**: https://acquisition-bond-grpc.korenet.cloud
- **Alternative**: https://bonds.korenet.cloud/acquisition

## Configuration

### Environment Variables

```yaml
ASPNETCORE_ENVIRONMENT: Production
BLOCKCHAIN_MODE: PRODUCTION
LLOYDS_INTEGRATION_MODE: PRODUCTION
PLATFORM_ACCESS_MODE: LIVE
SENTINEL_MONITORING_ENABLED: true
COSMOSDB_MIRRORING_ENABLED: true
KORELEDGER_SYNC_ENABLED: true
KOREID_AMLKYC_ENABLED: true
LICK_SIGNATURE_VALIDATION_ENABLED: true
KORECHAIN_NOTARIZATION_ENABLED: true
```

### Azure Key Vault Secrets

Required secrets in `koreconfigsa`:

- `JWT-API-KEY`: JWT secret for authentication
- `KORE_LICK_HMAC_KEY`: LICK HMAC key for signature validation
- `COSMOSDB_CONNECTION_STRING`: Cosmos DB connection string
- `STORAGE_CONNECTION_STRING`: Azure Storage connection string
- `SERVICEBUS_CONNECTION_STRING`: Service Bus connection string
- `LLOYDS_API_KEY`: Lloyd's API key (production)
- `KORECHAIN_API_KEY`: KoreChain API key

## Monitoring

### Health Checks

- **Liveness**: `GET /health` on port 8080
- **Readiness**: `GET /health/ready` on port 8080

### Metrics

- Prometheus metrics exposed on port 9090
- Application Insights integration
- Grafana dashboards available

### Alerts

Sentinel monitoring sends alerts to:
- `alerts@korenet.cloud`
- `compliance@korenet.cloud`
- `bryan@korechain.cloud`

Alert types:
- Claim submitted
- Window expiry (7-day warning)
- Unauthorized access attempts

## Documentation

### KIP Report Pack

The comprehensive KIP Report Pack includes:

1. **Transaction Core**: Bond summary, status, parties
2. **Messaging Evidence**: Bond creation messages, notarization
3. **Vault Evidence**: Vault certificates, tracking, escrow contracts
4. **Compliance & Approvals**: AML/KYC results, certifications, approvals
5. **Ledger & Notifications**: Ledger entries, system notifications, release codes
6. **Traces**: 
   - Hummingbird traces (Levels 1-5)
   - Deep ledger traces (Levels 3-4)
   - SniffSniff traces (Levels 1-5)
7. **Confirmations**: Bond certificate, Lloyd's policy, platform access
8. **Assurance & Anchors**: LICK + Benjii notarization, Lloyd's wrap, blockchain anchor

### Digital Signatures

All documents are digitally signed by:
- **BW Maiden** (Governor)
- **General Benjii** (Chief Technology Officer)
- **Kore Society Sovereign DAO Cooperative** (Authorized Representative)
- **Notary Public** (Certified Notary)

## Security

### Authentication

- JWT Bearer tokens for API access
- LICK HMAC-SHA256 signatures for attorney submissions
- Multi-signature authorization for high-value operations

### Encryption

- TLS 1.3 for data in transit
- AES-256-GCM for data at rest
- HSM-backed key storage in Azure Key Vault

### Compliance

- Enhanced due diligence (EDD) for all disbursements
- Real-time AML screening (15-second intervals)
- Sanctions checking (OFAC, EU, UN)
- PEP screening
- Continuous compliance monitoring

## Support

For issues or questions:
- **Email**: support@korenet.cloud
- **Documentation**: https://docs.korenet.cloud
- **Status Page**: https://status.korenet.cloud

## License

Copyright © 2024 Kore Collective (Pty) Ltd
Registration: 2020/118214/07

All rights reserved. This software is proprietary and confidential.
