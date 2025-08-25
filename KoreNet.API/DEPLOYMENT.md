KoreNet.API Deployment Notes

503 Application Error – Root Cause & Fix
- Symptoms:
  - Azure App Service korenetapi-prod returned 503 for /health, /swagger, /docs endpoints.
  - App failed cold start and lacked required configuration for PDF/Blob subsystems.
- Fix implemented:
  - Enabled AlwaysOn on App Service to prevent cold starts.
  - Ensured consistent port binding for containerized .NET app: WEBSITES_PORT=80 and ASPNETCORE_URLS=http://+:80 (Dockerfile exposes 80).
  - Added safe placeholder app settings to avoid runtime crashes when real secrets are unavailable:
    - Azure:Blob:ConnectionString=UseDevelopmentStorage=true
    - Azure:Blob:Container=payment-confirmations
    - Pdf:Storage:Provider=BlobOrLocal
    - Pdf:Idempotency:TTLSeconds=86400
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
