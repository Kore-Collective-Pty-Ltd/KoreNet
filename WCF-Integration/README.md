# KoreNet WCF Integration Suite

Complete enterprise-grade WCF integration for KoreNet infrastructure with three deployment approaches.

## Version: 7.7.77.7.7

## Overview

This comprehensive WCF integration provides three complete solutions:

### 1. Legacy IIS/Windows Server Integration (`Legacy-IIS/`)
- **Purpose**: Manage existing WCF services on IIS/Windows Server
- **Features**:
  - Automated service discovery and validation
  - IIS handler mapping configuration
  - Web.config validation and repair
  - Automated deployment with rollback
  - Health check verification
  - Comprehensive logging

### 2. Modern .NET 9 WCF Services (`Modern-WCF/`)
- **Purpose**: New CoreWCF services with full KoreNet integration
- **Features**:
  - .NET 9 CoreWCF implementation
  - Full KoreNet module integration via gRPC
  - LICK HMAC authentication
  - RabbitMQ/Redis messaging
  - Application Insights monitoring
  - Vault orchestration
  - Blockchain integration
  - Payment processing with SWIFT MT103
  - Automated PDF generation
  - Cross-module orchestration

### 3. Web API Migration (`WebAPI-Migration/`)
- **Purpose**: Migrate WCF to modern REST/gRPC APIs
- **Features**: (To be implemented)
  - REST API endpoints
  - gRPC service definitions
  - OpenAPI/Swagger documentation
  - Migration utilities

## Quick Start

### Deploy Legacy IIS Services
```powershell
cd Legacy-IIS/deploy
.\deploy-autofix.ps1 -TargetServer "localhost" -DeploymentPath "C:\inetpub\wwwroot\KoreNetWCF"
```

### Build Modern WCF Services
```bash
cd Modern-WCF/src
dotnet build
dotnet run
```

### Deploy to Kubernetes
```bash
cd Modern-WCF/deploy
kubectl apply -f kubernetes-deployment.yaml
```

### Deploy to Azure App Service
Use the GitHub Actions workflow or manual deployment:
```bash
az webapp deployment source config-zip \
  --resource-group wcf-migrate-rg \
  --name wcfmigrateautofix \
  --src wcf-services.zip
```

## Architecture

### Modern WCF Services Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    WCF Service Layer                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │  KoreOps.svc │  │  Vault.svc   │  │ Payment.svc  │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│              Orchestration Services                      │
│  ┌──────────────────┐  ┌──────────────────────────┐    │
│  │ Vault Orch.      │  │ Payment Processing       │    │
│  │ Blockchain Int.  │  │ Cross-Module Orch.       │    │
│  └──────────────────┘  └──────────────────────────┘    │
└─────────────────────────────────────────────────────────┘
                          │
          ┌───────────────┼───────────────┐
          ▼               ▼               ▼
┌─────────────────┐ ┌──────────┐ ┌──────────────┐
│ gRPC to Fabric  │ │ RabbitMQ │ │ Redis Cache  │
│ (fabric.korenet)│ │ Messaging│ │              │
└─────────────────┘ └──────────┘ └──────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────┐
│              KoreNet Infrastructure                      │
│  ┌──────┐  ┌──────┐  ┌───────────┐  ┌──────────┐      │
│  │Fabric│  │Vaults│  │Blockchain │  │ Payments │      │
│  └──────┘  └──────┘  └───────────┘  └──────────┘      │
└─────────────────────────────────────────────────────────┘
```

## Service Contracts

### IKoreOpsService (Main Orchestration)
- `ExecuteVaultOperationAsync` - Vault operations (CREATE, TRANSFER, SYNC)
- `ProcessPaymentAsync` - Payment processing with SWIFT MT103
- `ExecuteBlockchainTransactionAsync` - Blockchain operations (BTC, ETH, TRC20)
- `GetHealthStatusAsync` - Service health monitoring
- `ExecuteCrossModuleOperationAsync` - Cross-module orchestration

### Authentication

#### LICK HMAC Signatures
For internal module-to-module communication:
```
Headers:
  x-lick-sig: <HMAC-SHA256 signature>
  x-lick-ts: <Unix timestamp>
```

#### JWT Bearer Tokens
For external API access:
```
Authorization: Bearer <JWT token>
```

## Configuration

### Application Insights
- **Instrumentation Key**: `90092763-b33d-4c87-afe3-93a5bbfecda2`
- **Connection String**: Configured in appsettings.json
- **Telemetry**: Auto-collection for requests, dependencies, exceptions

### Azure Key Vault Integration
Secrets loaded from `koreconfigsa`:
- `LICK-SECRET-KEY` - LICK HMAC signature key
- `JWT-SECRET-KEY` - JWT signing key
- `RABBITMQ-PASSWORD` - RabbitMQ password
- `BITCOIN-RPC-PASSWORD` - Bitcoin Core RPC password

### Endpoints

#### Development
- WCF Services: `http://localhost:5000/*.svc`
- Health: `http://localhost:5000/health`

#### Production
- WCF Services: `https://wcf.korenet.cloud/*.svc`
- Health: `https://wcf.korenet.cloud/health`

## Integration Points

### gRPC Services
- **Fabric**: `fabric.korenet.cloud:443` - Core fabric layer
- **Vault**: `vault.korenet.cloud:443` - Vault operations

### Messaging
- **RabbitMQ**: Exchange `korenet.events` for event publishing
- **Redis**: Cache layer for session and data caching

### APIs
- **KoreNet API**: `https://api.korenet.cloud` - REST API integration

### Blockchain Nodes
- **Bitcoin Core**: `bitcoin-node:8332` - Bitcoin RPC endpoint

## Deployment

### Local Development
```bash
cd Modern-WCF/src
dotnet run
```

### Docker
```bash
cd Modern-WCF/deploy
docker build -t wcf-services:7.7.77.7.7 -f Dockerfile ../src
docker run -p 80:80 wcf-services:7.7.77.7.7
```

### Kubernetes
```bash
kubectl apply -f Modern-WCF/deploy/kubernetes-deployment.yaml
```

### Azure App Service
Automated via GitHub Actions or manual:
```bash
az webapp deployment source config-zip \
  --resource-group wcf-migrate-rg \
  --name wcfmigrateautofix \
  --src publish.zip
```

## Monitoring

### Application Insights
- Request telemetry
- Dependency tracking
- Exception logging
- Custom metrics

### Health Checks
- gRPC connectivity to Fabric
- RabbitMQ connection status
- Redis availability
- Service component health

### Logging
- Structured logging with Serilog
- Console output
- Application Insights integration
- JSON log files

## Testing

### Service Endpoints
```powershell
# Test KoreOps Service
Invoke-WebRequest -Uri "http://localhost:5000/KoreOps.svc?wsdl"

# Test Health Endpoint
Invoke-WebRequest -Uri "http://localhost:5000/health"
```

### SOAP Client Test
```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:kor="http://korenet.cloud/services/2024">
   <soapenv:Header/>
   <soapenv:Body>
      <kor:GetHealthStatusAsync/>
   </soapenv:Body>
</soapenv:Envelope>
```

## Production Checklist

- [ ] Application Insights configured
- [ ] Azure Key Vault secrets loaded
- [ ] LICK authentication tested
- [ ] JWT authentication configured
- [ ] gRPC connectivity to Fabric verified
- [ ] RabbitMQ connection established
- [ ] Redis cache accessible
- [ ] Bitcoin Core node configured
- [ ] SSL certificates installed
- [ ] Health checks passing
- [ ] Monitoring alerts configured
- [ ] Backup and disaster recovery tested

## Support

For issues or questions:
- Review logs in Application Insights
- Check health endpoint: `/health`
- Verify Azure Key Vault connectivity
- Confirm gRPC endpoints are accessible
- Validate LICK signatures

## Version History

### 7.7.77.7.7 (Current)
- Initial release with three deployment approaches
- Full KoreNet integration
- LICK HMAC authentication
- Application Insights monitoring
- Cross-module orchestration
- Blockchain integration
- Payment processing with SWIFT MT103
