# ESSL Security

## Authentication

- JWT-based authentication for all API endpoints
- Local dev: static secret from environment variable (`JWT_SECRET`)
- Production: secret stored in Azure Key Vault (`koreconfigsa`)
- Token expiry: configurable (default 24 hours)
- Password hashing: bcrypt with auto-generated salt

## Secrets Management

### Local Development
- Secrets defined in `.env` file (copied from `.env.example`)
- `.env` is in `.gitignore` - never committed

### Production (Azure)
- Application secrets stored in Azure Key Vault `koreconfigsa`
  - Database credentials
  - JWT secret
  - API keys
  - Event Hubs connection strings
- TLS certificates stored in Azure Key Vault `korenet-kv`
  - Wildcard certificates for `*.korenet.cloud`
- Secrets injected into AKS via CSI Secrets Store driver
- No secrets in Kubernetes manifests or Helm values

## Network Security

### Kubernetes
- Network policies restrict inter-pod communication
- Only ingress-nginx namespace can reach service pods
- Services communicate within the `korenet` namespace only
- Non-root container execution enforced via PodSecurityContext

### Azure
- VNet with subnet isolation (AKS subnet, DB subnet)
- PostgreSQL in private subnet with private DNS
- Redis with TLS-only connections (minimum TLS 1.2)
- NSG rules restrict traffic to necessary ports

### TLS
- All ingress traffic encrypted with TLS
- Wildcard certificate from Azure Key Vault (`korenetcloud` secret)
- SSL redirect enforced via nginx annotations
- HTTP/2 enabled on all ingresses

## OWASP Baseline

| Control | Implementation |
|---------|---------------|
| Input validation | Pydantic v2 models for all request bodies |
| Authentication | JWT with bcrypt password hashing |
| Authorization | Tenant-scoped data access |
| SQL injection | SQLAlchemy ORM (parameterized queries) |
| XSS | React auto-escaping, JSON API responses |
| CSRF | JWT Bearer token (not cookie-based) |
| Security headers | CORS middleware with configurable origins |
| Dependency scanning | `safety` (Python), `npm audit` (JS) in CI |
| Container scanning | Trivy scan in CI pipeline |

## CI/CD Security

- Dependency scanning in validate stage
- Container image scanning before deployment
- No secrets in pipeline YAML (uses variable groups + Key Vault)
- Branch policies recommended (see deployment-azure.md)

## Incident Response

See [runbooks/](runbooks/) for:
- Security incident response procedures
- Credential rotation procedures
- Data breach response plan
