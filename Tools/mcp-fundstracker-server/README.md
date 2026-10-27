# Funds Tracker MCP

Read-only backend requests use the existing explicit bearer configuration in this order:
`API_TOKEN`, `JWT_BEARER`, then `KORENET_PROD_TOKEN`. Do not put credential values in this repository.

When the selected bearer value is empty or blank, `DefaultAzureCredential` acquires a short-lived
token using the deployment's existing Workload Identity. Set `KORENET_API_SCOPE` to
the backend's accepted scope; the default is `api://korenet-production/.default`,
matching the vault client's source convention. SDK tokens are cached and refreshed
within 60 seconds of expiry. Explicit bearer configuration remains operator-managed.

Credential acquisition shares the `HTTP_TIMEOUT_MS` request deadline. Missing,
expired or invalid SDK tokens fail before any backend GET. HTTP authorization failures
propagate through the existing tool failure and error-routing path without retries,
anonymous fallback or alternate credentials. Redirects are rejected.

The backend must independently accept the token issuer/audience and authorize the
caller for its read endpoints. This client repair changes no API policy, RBAC grant,
vault balance, payroll state or live deployment. A successful build or test is not
evidence that production access or payroll hydration has been verified.

From this directory, run `npm ci --ignore-scripts`, `npm test`, `npm run typecheck`,
`npm run lint`, and `npm run build`. Tests mock credentials and HTTP; they do not
access production vaults or submit transactions.