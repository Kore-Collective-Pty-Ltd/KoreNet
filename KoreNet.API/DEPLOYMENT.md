KoreNet.API Deployment Notes

503 Application Error – Root Cause & Fix
- Symptoms:
  - Azure App Service korenetapi-prod returned 503 for /health, /swagger, /docs endpoints.
  - App failed cold start and lacked required configuration for PDF/Blob subsystems.
- Fix implemented:
  - Enabled AlwaysOn on App Service to prevent cold starts.
  - Ensured consistent port binding for containerized .NET app: WEBSITES_PORT=80 and ASPNETCORE_URLS=http://+:80 (Dockerfile exposes 80).
  - Added safe placeholder app settings to avoid runtime crashes when real secrets are unavailable:
    - Azure__Blob__ConnectionString=UseDevelopmentStorage=true
    - Azure__Blob__Container=payment-confirmations
    - Pdf__Storage__Provider=BlobOrLocal
    - Pdf__Idempotency__TTLSeconds=86400
  - Kept Swagger GET/HEAD redirect handlers and probes in place to validate readiness.
- Verification:
  - GitHub Actions deploy workflow echoes app settings and container config.
  - App diagnostics logs enabled; short log tail captured startup errors if any.
  - Probes run for:
    - GET /health (expects 200 with version)
    - GET /swagger/index.html (200)
    - GET /swagger/v1/swagger.json (200)
    - HEAD /, /swagger, and -L /docs/openapi (200)
- Follow-ups:
  - Replace placeholders with production secrets in Azure App Settings.
  - Keep AlwaysOn enabled for consistent availability.
  - Use the manual diagnostics workflow to quickly collect app settings/logs and probe endpoints when CI checks are blocked.


KoreNet.API deployment trigger

This file exists to trigger CI/CD on pushes to main for App Service provisioning and deployment.
Configuration placeholders and gating flags

Key Vault-backed secrets (stored in koreconfigsa) and their App Service references:
- ConnectionStrings__RabbitMQ = @Microsoft.KeyVault(SecretUri=https://koreconfigsa.vault.azure.net/secrets/RabbitMQ-ConnectionString)
  - Secret value (production): amqp://korenet:[from AKS values]@rabbitmq:5672/ (populated from Infrastructure/helm/korenet-umbrella/values.yaml; falls back to minimal-values.yaml; placeholder only if missing)
- ConnectionStrings__Redis = @Microsoft.KeyVault(SecretUri=https://koreconfigsa.vault.azure.net/secrets/Redis-ConnectionString)
  - Secret value (placeholder): localhost:6379
- ConnectionStrings__FabricDb = @Microsoft.KeyVault(SecretUri=https://koreconfigsa.vault.azure.net/secrets/FabricDb-ConnectionString)
  - Secret value (placeholder): Server=localhost;Database=KoreNetFabric;Trusted_Connection=False;User Id=sa;Password=Your_password123;TrustServerCertificate=true;
- Azure__Blob__ConnectionString = @Microsoft.KeyVault(SecretUri=https://koreconfigsa.vault.azure.net/secrets/Azure-Blob-ConnectionString)
  - Secret value (placeholder): UseDevelopmentStorage=true

Non-secret app settings applied via workflows:
- Azure__Blob__Container=payment-confirmations
- Pdf__Storage__Provider=BlobOrLocal
- Pdf__Idempotency__TTLSeconds=86400
- WEBSITES_PORT=80
- ASPNETCORE_URLS=http://+:80
- DOTNET_RUNNING_IN_CONTAINER=true
- AlwaysOn=true

Temporary health-check gating flags that can be set in App Service if needed to allow the host to boot:
- HealthChecks__RabbitMQ__Enabled=false
- HealthChecks__Redis__Enabled=false
- HealthChecks__FabricDb__Enabled=false

Verification probes expected after restart:
- GET /health → 200
- GET /swagger/index.html → 200
- GET /swagger/v1/swagger.json → 200
- HEAD / and HEAD /swagger → non-503 (with /swagger redirecting to /swagger/index.html)
Key Vault configuration (koreconfigsa)

Add these placeholder secrets to the Azure Key Vault named koreconfigsa. Replace with production values when available.

- RabbitMQ-ConnectionString = amqp://guest:guest@localhost:5672/
- Redis-ConnectionString = localhost:6379
- FabricDb-ConnectionString = Server=localhost;Database=KoreNetFabric;Trusted_Connection=False;User Id=sa;Password=Your_password123;TrustServerCertificate=true;
- Azure-Blob-ConnectionString = UseDevelopmentStorage=true

App Service app settings

Configure the App Service korenetapi-prod to use Key Vault references for secrets and direct values for non-secrets.

Key Vault references (in App Settings):
- ConnectionStrings__RabbitMQ = @Microsoft.KeyVault(SecretUri=https://koreconfigsa.vault.azure.net/secrets/RabbitMQ-ConnectionString)
- ConnectionStrings__Redis = @Microsoft.KeyVault(SecretUri=https://koreconfigsa.vault.azure.net/secrets/Redis-ConnectionString)
- ConnectionStrings__FabricDb = @Microsoft.KeyVault(SecretUri=https://koreconfigsa.vault.azure.net/secrets/FabricDb-ConnectionString)
- Azure__Blob__ConnectionString = @Microsoft.KeyVault(SecretUri=https://koreconfigsa.vault.azure.net/secrets/Azure-Blob-ConnectionString)

Non-secret settings (direct values):
- Azure__Blob__Container = payment-confirmations
- Pdf__Storage__Provider = BlobOrLocal
- Pdf__Idempotency__TTLSeconds = 86400
- WEBSITES_PORT = 80
- ASPNETCORE_URLS = http://+:80
- DOTNET_RUNNING_IN_CONTAINER = true
- AlwaysOn = true

Managed Identity and Key Vault access

- Ensure the App Service has a system-assigned managed identity.
- Grant the identity access to koreconfigsa:
  - Role assignment: Key Vault Secrets User (RBAC) on the vault scope.
  - Access policy: secrets get, list (for environments that still require access policies).
- After setting the above, Key Vault references will resolve automatically at runtime.

Temporary workarounds

- If startup is blocked by RabbitMQ connectivity in production, temporarily disable its health check:
  - HealthChecks:RabbitMQ:Enabled = false
- Re-enable the flag when RabbitMQ is available and configured with real credentials.
- Keep placeholder secrets in Key Vault only until production secrets are ready.

Verification steps

- Echo applied settings in CI workflow run logs (filtered): ConnectionStrings__*, Azure__Blob__*, Pdf:*, core port vars, AlwaysOn.
- Restart with backoff then probe:
  - GET /health → 200
  - GET /swagger/index.html → 200
  - GET /swagger/v1/swagger.json → 200
- If DNS issues are suspected, test via direct IP:
  - https://4.236.240.87/health

Future preparation: MT103 PDF handling and wallet endpoints

- PDF/Blob storage placeholders ensure MT103 generation can write to storage without failing when real blobs are not yet provisioned.
- Keep Pdf:Storage:Provider=BlobOrLocal to allow local fallback; switch to Azure Blob-only when production storage is confirmed.
- Wallet endpoints rely on exchange or chain providers; gate any external dependency health checks similarly if needed during initial bootstrap (use HealthChecks:*:Enabled flags per provider).

Current production status (as of 2025-08-30)
- App Service: korenetapi-prod
- Key Vault: koreconfigsa
- Managed Identity: enabled and resolving Key Vault references
- Core app settings confirmed:
  - WEBSITES_PORT=80
  - ASPNETCORE_URLS=http://+:80
  - DOTNET_RUNNING_IN_CONTAINER=true
  - AlwaysOn=true
- Connection strings via Key Vault references:
  - ConnectionStrings__RabbitMQ
  - ConnectionStrings__Redis
  - ConnectionStrings__FabricDb
  - Azure__Blob__ConnectionString
- Non-secret settings:
  - Azure__Blob__Container=payment-confirmations
  - Pdf__Storage__Provider=BlobOrLocal
  - Pdf__Idempotency__TTLSeconds=86400
- Live probes (expected 200 and currently healthy):
  - GET /health → 200
  - GET /swagger/index.html → 200
  - GET /swagger/v1/swagger.json → 200

Runbook: quick reapply of config-only without rebuild
1) Navigate to Actions → “App Service: Config Only (KoreNet.API)”
2) Dispatch with optional gating inputs if a dependency is down:
   - HealthChecks__RabbitMQ__Enabled=false (or Redis/FabricDb accordingly)
3) The workflow will:
   - Ensure App Service exists, enable AlwaysOn
   - Set core non-secret app settings
   - Populate Key Vault secrets (RabbitMQ derived from AKS values; placeholders for others unless you change them)
   - Apply Key Vault references in App Settings
   - Restart with backoff, tail logs, and probe endpoints

Updating production secrets
- Update in Key Vault koreconfigsa:
  - RabbitMQ-ConnectionString
  - Redis-ConnectionString
  - FabricDb-ConnectionString
  - Azure-Blob-ConnectionString
- No code changes required; App Service resolves references automatically via Managed Identity.
