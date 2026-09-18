# KoreVaults-Based KYC Upgrade

KoreVaults is the portal base for the KYC upgrade. The dashboard exposes an authenticated
`/kyc` workspace launch and a read-only `/api/kyc-workspace` integration descriptor.

## Configuration

Set `KOREVAULTS_KYC_ORIGIN` to the approved HTTPS origin serving KoreKYC. Leave it unset
until that service is deployed and accepted. There is no guessed production URL.
Only an origin on the default HTTPS port is accepted; credentials, paths, query
parameters, fragments, control characters and backslashes fail closed.

The existing shared dashboard authentication runs first. A user session is also required
by the workspace blueprint. The destination performs its own delegated OIDC login;
no dashboard cookie, bearer token, applicant data or financial vault identifier is
forwarded. Matching identity-provider registration can provide SSO but is not configured
by this source change. Browser referrer transmission and response caching are disabled.

Valid UUID `X-Correlation-ID` request headers are preserved on responses. Missing or
malformed values receive a generated UUID; blueprint JSON errors and the integration
descriptor include the same value. Early responses from the shared authentication
middleware retain their body and receive the trace header. Correlation is not appended
to the external launch URL, and no cross-origin trace continuity is claimed.

## Ownership Boundary

- KoreVaults owns the entry point and surrounding portal navigation.
- KoreKYC owns consent, captured evidence, review, retention and verification sessions.
- Financial vault balances, ledger state, transfers, keys and MCP tool grants are unchanged.
- No KYC evidence has been migrated into KoreVaults storage by this integration.
- Deployment, native-device validation and production biometric-provider acceptance
  are not claimed by a working launch route.

## Verification

Run the isolated Flask tests:

```powershell
uv run --isolated --no-project --python 3.11 --with pytest --with flask python -m pytest services/vault-dashboard/tests/test_kyc_workspace.py --noconftest -o addopts= -q
```

These tests verify authentication, missing configuration, pinned destinations and no
identity leakage. They do not call a live KYC service. The dashboard Dockerfile's
`COPY . .` includes the workspace module in its existing image build.