# UBS — Onboarding Links

Tenant: TENANT-UBS (slug `ubs`) — UBS Group AG
Initial user: UBS@korenet.cloud

## Tenant portal
- Portal:            https://ubs.korenet.cloud
- Onboarding wizard: https://ubs.korenet.cloud/onboarding

## Credential capture pages (submit bank material here — never by email/chat)
- H2H credentials:      https://ubs.korenet.cloud/onboarding/h2h-credentials
- Certificate exchange: https://ubs.korenet.cloud/onboarding/certificates
- Banking details:      https://ubs.korenet.cloud/onboarding/banking-details
- Operations contacts:  https://ubs.korenet.cloud/onboarding/contacts
- USettle acceptance:   https://ubs.korenet.cloud/onboarding/usettle

## API endpoints
- Production API:  https://api.korenet.cloud
- Sandbox API:     https://api-sandbox.korenet.cloud
- RealKore (prod): https://api.korenet.cloud/v1/realkore
- RealKore (sbx):  https://api-sandbox.korenet.cloud/v1/realkore
- Auth issuer:     https://auth.korenet.cloud  (audience: korenet-fleet)

## Offline copies in this pack
- onboarding/h2h-credential-capture.html — local worksheet; exports the same
  JSON the portal page accepts
- rails/rails.production.yaml / rails.sandbox.yaml — machine-readable rail stack

Portal paths are the rollout targets per RB-UBS-TENANT-PORTAL-ROLLOUT-001;
confirm availability with the platform operator at kickoff.
