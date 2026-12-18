# Graph Federation Reconciliation

- Verification time: 2026-09-14T03:08:50.950Z.
- Original request correlation: f6f3d1ce-214c-4a19-8abf-a4bd05ddfa1e.
- Source: authenticated Microsoft Graph GET `/v1.0/applications(appId='806affba-91cf-427b-b5bd-2442e24b4961')/federatedIdentityCredentials`, tenant c44685be-fd01-4433-a3b6-c46d3e11b82c. Two independent reads; no next page returned.
- Exact record verified: af4a89dc-50e2-4535-b8cd-ebb28e86da92.
- Name: approval-restore-korenet-deploy.
- Subject: system:serviceaccount:korenet:korenet-deploy.
- Issuer: https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/.
- Audience: api://AzureADTokenExchange.

Excluding the exact record above, SHA-256 of the remaining normalized records
equals the approved dry-run snapshot:
`2d1dc05e7d55b4aac34bce096344ff71971aad82297791d84c92434c5071ae0a`.

Normalization preserves field order `id,name,issuer,subject,audiences`, sorts
audiences and then records by ID, and hashes compact JSON. Duplicate IDs were
rejected. Descriptions and other fields are outside this snapshot contract.

The observed Graph configuration is reconciled. This read-only check did not
create, retry, or delete a trust, and does not change the original runbook's
reported failure status. The cause of its immediate post-create verification
failure is not established. No claim of successful Graph token exchange,
application recovery, deployment, or certification is made. NO_GO remains.

Approved request: [live parameters](approval-graph-federation-execute-d57ea784.parameters.json).