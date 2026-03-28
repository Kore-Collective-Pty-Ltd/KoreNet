Welcome Pack — Sarah Thompson (Production)
--------------------------------------------

Dear Sarah,

Welcome to Kore Collective and the KoreNet ecosystem! We are delighted to have you join our team. This welcome pack provides you with all the essential information, credentials, and resources you need to get started with KoreNet.

## About Kore Collective

**Kore Collective Pty Ltd**  
Registration Number: 2020/118214/07

Kore Collective is a financial technology company specializing in universal payment gateway and settlement systems. Our flagship product, KoreNet, enables high-value financial transactions across traditional banking networks, blockchain platforms, and cryptocurrency exchanges.

## Your Role & Access

**Name:** Sarah Thompson  
**Email:** sarah.thompson@korenet.cloud  
**User Type:** Standard User  
**Access Level:** KoreNet Platform Access  
**Start Date:** November 12, 2025

## Getting Started

### 1. System Access

Your KoreNet credentials will be provided separately via secure channel. Once you receive them, you can access:

- **KoreNet API Gateway:** https://api.korenet.cloud
- **KoreNet Documentation Portal:** https://docs.korenet.cloud
- **Global Mesh Dashboard:** https://globalmesh.korenet.cloud
- **Command Center:** https://command.korenet.cloud

### 2. Initial Setup Steps

**Step 1: Complete User Registration**
```bash
POST /api/onboarding/register
Content-Type: application/json

{
  "preferredName": "Sarah Thompson",
  "email": "sarah.thompson@korenet.cloud",
  "userType": "standard",
  "requestedVaultAccess": []
}
```

**Step 2: Configure Your Environment**

For local development, you'll need:
- .NET 9.0 SDK
- SQL Server 2022
- RabbitMQ
- Redis
- Docker (optional)

**Step 3: Clone the Repository**
```bash
git clone https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git
cd KoreNet
```

**Step 4: Build and Run**
```bash
dotnet restore
dotnet build
cd KoreNet.API
dotnet run
```

### 3. Authentication & Security

**API Authentication:**
- All API requests require JWT Bearer token authentication
- Tokens are issued after successful login
- Include in request headers: `Authorization: Bearer {your-jwt-token}`

**Key Vault Access:**
- Production secrets are stored in Azure Key Vault: `koreconfigsa`
- Certificate secrets are stored in: `korenet-kv`
- Use DefaultAzureCredential for authentication

**Security Best Practices:**
- Never commit secrets or API keys to source control
- Use environment variables for local development
- Rotate credentials regularly
- Report any security concerns immediately to: security@korenet.cloud

### 4. Development Environment

**Repository Structure:**
```
KoreNet/
├── KoreNet.API/              # Main API Gateway
├── Fabric.Data/              # gRPC Data Layer
├── Common.Fabric/            # Shared Libraries
├── KoreChain.Validators/     # Blockchain Validators
├── Infrastructure/           # Deployment & Helm Charts
├── docs/                     # Documentation
└── deliverables/             # Client Deliverables
```

**Key Technologies:**
- Backend: .NET 9, C#, ASP.NET Core
- Data: PostgreSQL, Entity Framework Core
- Communication: gRPC, RabbitMQ, Redis
- Blockchain: Ethereum, Bitcoin, Tron, Polygon, BSC, Avalanche, Arbitrum
- Deployment: Docker, Kubernetes (AKS), Helm
- CI/CD: GitHub Actions

### 5. Important Documentation

**Essential Reading:**
1. `README.md` - System overview and architecture
2. `user-onboarding-guide.md` - User onboarding process
3. `docs/AKS_ROLLOUT_USAGE.md` - Deployment guide
4. `docs/DNS-CONFIGURATION.md` - DNS setup
5. `docs/SSL_CERTIFICATE_MANAGEMENT.md` - TLS certificates

**API Documentation:**
- Vault Operations: `/api/vault/*`
- Transfer Operations: `/api/transfer/*`
- Identity Operations: `/api/identity/*`
- Escrow Operations: `/api/escrow/*`

**Postman Collections:**
Located in `deliverables/` directory:
- Bitcoin-Bank-Bridge Master Collection
- KoreNet Transfer Endpoints
- KoreNet OpenBanking API
- KoreNet DAO Approval System

### 6. Development Workflow

**Branch Naming Convention:**
```bash
git checkout -b devin/$(date +%s)-feature-name
```

**Testing:**
```bash
# Run unit tests
dotnet test

# Run integration tests
dotnet test --filter Category=Integration

# Run linting (frontend)
cd frontend && npx eslint src/
```

**Creating Pull Requests:**
1. Create feature branch
2. Implement changes with tests
3. Run lint checks
4. Create PR with descriptive title
5. Wait for CI checks to pass
6. Request review from team

### 7. Key Contacts

**Technical Leadership:**
- Bryan Maiden (bryan@korechain.cloud) - @Bryankore
- Technical Lead & System Architect

**Support Channels:**
- Integration Support: kore-ops@korenet.cloud
- Infrastructure Support: infra@korenet.cloud
- Security Issues: security@korenet.cloud
- General Inquiries: support@korenet.cloud

**Emergency Contact:**
- 24/7 Operations: ops@korenet.cloud

### 8. System Architecture Overview

**KoreNet v77777.7.7** implements a 6-layer payment processing architecture:

**Layer 0: Account Validation**  
Zero-value test transactions to confirm account status

**Layer 1: Settlement Posting**  
Domestic (SARB/Samos) and cross-border (Nostro) settlements

**Layer 2: Ledger Posting**  
Common ledger updates after settlement confirmation

**Layer 3: Merge & Reconcile**  
Balance reconciliation and consistency validation

**Layer 4: Payment Execution**  
T+0 flash settlement and payment processing

**Layer 5: Product Integration**  
KoreVault, KoreNet, and ecosystem synchronization

**Key Modules:**
- **KoreNet.API** - REST API Gateway
- **Fabric.Data** - gRPC Data Access Layer
- **KoreChain.Validators** - Multi-chain blockchain validation
- **KoreGuard.Module** - AI fraud detection
- **KoreRouter.Module** - Optimal payment routing
- **KoreSettlement.Module** - Real-time settlement
- **KoreVault.Master** - Master vault orchestration

### 9. Compliance & Regulatory

KoreNet operates under strict compliance frameworks:

- **AML/KYC**: Automated verification and screening
- **OFAC Screening**: Sanctions list validation
- **SARB Compliance**: South African Reserve Bank regulations
- **Basel III**: Risk weight calculations
- **FATF Standards**: Financial Action Task Force compliance
- **Multi-jurisdiction**: Support for US, EU, UK, APAC regulations

### 10. Blockchain Integration

**Supported Networks:**
- Bitcoin (BTC)
- Ethereum (ETH) - ERC20 tokens
- Tron (TRX) - TRC20 tokens
- Polygon (MATIC)
- Binance Smart Chain (BSC)
- Avalanche (AVAX)
- Arbitrum (ARB)

**Supported Tokens:**
- USDT (ERC20, TRC20)
- USDC (ERC20)
- Native tokens on all supported chains

### 11. Monitoring & Observability

**Health Checks:**
- API Gateway: https://api.korenet.cloud/health
- Individual services: `{service-url}/health`

**Monitoring Tools:**
- OpenTelemetry for distributed tracing
- Prometheus for metrics collection
- Grafana dashboards (Infrastructure/grafana/)
- Jaeger for trace visualization

**Logging:**
- Structured JSON logging
- Encrypted audit trails
- Immutable transaction logs

### 12. Training Resources

**Recommended Learning Path:**

**Week 1: Fundamentals**
- Review system architecture documentation
- Set up local development environment
- Complete API authentication tutorial
- Explore Postman collections

**Week 2: Core Systems**
- Study vault operations and management
- Learn transfer processing workflows
- Understand compliance validation
- Practice with test transactions

**Week 3: Advanced Topics**
- Blockchain integration patterns
- Multi-signature workflows
- Escrow smart contracts
- Real-time settlement processing

**Week 4: Production Operations**
- Deployment procedures
- Monitoring and alerting
- Incident response
- Security best practices

### 13. Tools & Access

**Required Tools:**
- Visual Studio 2022 or VS Code
- .NET 9.0 SDK
- Docker Desktop
- Postman or similar API client
- Git
- Azure CLI (for Key Vault access)
- kubectl (for Kubernetes operations)

**Optional Tools:**
- Helm (for chart management)
- Terraform (for infrastructure)
- pgAdmin (for PostgreSQL)
- Redis Commander (for Redis)

### 14. Code Quality Standards

**Best Practices:**
- No comments unless explicitly requested
- Follow existing code conventions
- Verify library availability before use
- Place all imports at top of files
- Write general-purpose solutions
- Never modify tests to make them pass
- Security first - never expose secrets

**Code Review Checklist:**
- Tests pass locally
- Linting passes
- No hardcoded secrets
- Documentation updated
- PR description complete
- CI checks pass

### 15. Deployment Information

**Production Environment:**
- **Cloud Provider:** Azure
- **Kubernetes Cluster:** akskoreneet
- **Resource Group:** korenetprod
- **Container Registry:** korenetsacr.azurecr.io
- **Namespace:** korenet
- **Version:** 77777.7.7

**Deployment Process:**
1. Code merged to main branch
2. GitHub Actions builds Docker images
3. Images pushed to Azure Container Registry
4. Helm charts deployed to AKS
5. Health checks validate deployment
6. Monitoring confirms service availability

### 16. Next Steps

**Your First Week:**

**Day 1:**
- [ ] Review this welcome pack thoroughly
- [ ] Set up your development environment
- [ ] Clone the KoreNet repository
- [ ] Complete user registration
- [ ] Join team communication channels

**Day 2:**
- [ ] Build and run KoreNet locally
- [ ] Explore API documentation
- [ ] Test authentication with Postman
- [ ] Review system architecture documentation

**Day 3:**
- [ ] Study vault operations
- [ ] Practice transfer workflows
- [ ] Review compliance requirements
- [ ] Explore blockchain integration

**Day 4:**
- [ ] Complete first code contribution
- [ ] Create your first pull request
- [ ] Participate in code review
- [ ] Learn deployment procedures

**Day 5:**
- [ ] Shadow production operations
- [ ] Review monitoring dashboards
- [ ] Understand incident response
- [ ] Meet with team members

### 17. Additional Resources

**External Documentation:**
- .NET Documentation: https://docs.microsoft.com/dotnet
- gRPC Documentation: https://grpc.io/docs
- Kubernetes Documentation: https://kubernetes.io/docs
- Azure Documentation: https://docs.microsoft.com/azure

**Internal Resources:**
- Team Wiki: (to be provided)
- Teams Workspace: (to be provided)
- Jira Board: (to be provided)
- Confluence: (to be provided)

### 18. Troubleshooting

**Common Issues:**

**Issue: Cannot connect to API**
- Verify VPN connection if required
- Check DNS resolution: `nslookup api.korenet.cloud`
- Verify JWT token is valid and not expired
- Check firewall rules for port 443

**Issue: Build failures**
- Ensure .NET 9.0 SDK is installed
- Run `dotnet restore` to restore packages
- Clear NuGet cache: `dotnet nuget locals all --clear`
- Check for missing dependencies

**Issue: Database connection errors**
- Verify SQL Server is running
- Check connection string in appsettings.json
- Ensure database exists and migrations are applied
- Verify credentials and permissions

**Issue: Docker/Kubernetes issues**
- Check Docker Desktop is running
- Verify kubectl context: `kubectl config current-context`
- Check pod status: `kubectl get pods -n korenet`
- Review logs: `kubectl logs <pod-name> -n korenet`

### 19. Security Reminders

**Critical Security Rules:**
- Never commit secrets to source control
- Never share credentials via email or chat
- Use Azure Key Vault for all production secrets
- Report suspicious activity immediately
- Follow principle of least privilege
- Enable MFA on all accounts
- Keep dependencies updated
- Review security advisories regularly

### 20. Welcome Message

Sarah, we are excited to have you as part of the Kore Collective team! KoreNet is a sophisticated financial technology platform, and we're here to support you every step of the way as you learn and grow with us.

Don't hesitate to reach out with questions - no question is too small. We encourage collaboration, continuous learning, and innovation. Your fresh perspective and contributions will be valuable to our mission of building world-class payment infrastructure.

Welcome aboard!

---

**Document Information:**
- Generated: November 12, 2025
- Version: 1.0
- Document Owner: Kore Collective Operations
- Next Review: December 12, 2025

**Acknowledgment:**
Please confirm receipt of this welcome pack by replying to: onboarding@korenet.cloud

---

© 2025 Kore Collective Pty Ltd. All rights reserved.  
Registration Number: 2020/118214/07
