# Azure Deployment Plan

Status: Validated

## Objective
Add persistent storage for the safe combined treasury/SWIFT request intake flow by using the existing Azure PostgreSQL-backed approvals service, while keeping the UI as a single combined request screen and preserving the non-execution safety model.

## Mode
MODIFY

## Current Workspace Findings
- Frontend combined request UI already exists in `frontend/src/components/InternationalSwiftTransfer.tsx` and currently stores submitted requests only in local component state.
- Admin reviewer UI already exists in `AdminPortal/src/components/TransferApprovalDashboard.tsx` and currently uses seeded in-memory data.
- The workspace already contains a dedicated approvals service at `src/modules/KoreNet.Approvals/KoreNet.Approvals.Host`.
- That approvals host is already wired for PostgreSQL persistence through `KoreNet.Approvals.Infrastructure.Persistence.ApprovalsDbContext`.
- The repo also contains shared operational approval entities in `Fabric.Data`, confirming that approval persistence is an established pattern in Azure PostgreSQL.

## Selected Architecture
- Keep the single combined request screen in the frontend.
- Persist submitted request packages by calling the existing approvals host API at `/api/v1/approvals`.
- Extend the approvals API contract only where needed so the combined request payload and review queue data can be stored and retrieved safely.
- Keep the back-office approval console read/write against persisted approval records instead of seeded in-memory state.
- Preserve the safety boundary: request capture, review, and status transitions only. No funds movement, no SWIFT dispatch, no release execution.

## Azure Service Alignment
- Database: existing Azure PostgreSQL-backed approvals persistence.
- API: existing ASP.NET approvals host.
- Frontend: existing React combined request screen.
- Admin portal: existing React/Vite approvals console.

## Planned Changes
1. Extend the approvals host request contract to accept safe treasury/SWIFT request metadata needed by the combined UI.
2. Add query support in the approvals host for queue-style listing suitable for the admin approval console.
3. Update the frontend combined request screen to POST approval requests to the approvals API instead of storing them only in local state.
4. Update the admin portal approvals console to load persisted pending approvals from the API and submit approve/reject actions back to the approvals host.
5. Keep the existing compliance gating and explicit non-execution messaging intact across both UIs.

## Data Model Strategy
- Reuse the existing approvals persistence model and store request-specific fields in policy key, subject metadata, and audit/step history where possible.
- Avoid introducing a separate database or parallel storage path.
- Avoid schema changes unless the existing approvals contract proves insufficient during implementation.

## Validation Plan
- Run targeted diagnostics on touched frontend, admin, and approvals host files.
- Run narrow build or typecheck commands for the touched projects when dependencies/tooling are available.
- If local builds are blocked by missing dependencies, report that explicitly and leave code statically clean.

## Risks And Constraints
- Local build execution is currently constrained by missing Node/.NET toolchain components in parts of the workspace.
- The frontend and admin portal may need a small shared API shape alignment to consume persisted approval records consistently.
- If the existing approvals host contract is too narrow, a minimal API extension is preferred over adding a new service.

## Execution Summary
Pending approval to implement the API and UI changes described above.

## Section 7: Validation Proof
- Confirmed the azd service paths in `azure.yaml` resolve in this workspace: `./KoreNet.API` and `./src/korenow`.
- Created the local azd environment file at `.azure/production/.env` with:
	- `AZURE_ENV_NAME=production`
	- `AZURE_SUBSCRIPTION_ID=5ebb02ce-71f3-409b-91d3-e33bd7352b03`
	- `AZURE_LOCATION=eastus2`
	- `AZURE_RESOURCE_GROUP=korenet-eastus2`
- Updated `azure.yaml` to use `docker.remoteBuild: true` for both container app services so azd no longer depends on a local Docker daemon.
- Ran `azd provision --preview --no-prompt -e production` successfully.
- Preview result summary:
	- Subscription: `Microsoft Azure Sponsorship (5ebb02ce-71f3-409b-91d3-e33bd7352b03)`
	- Location: `East US 2`
	- Resource group: `korenet-eastus2`
	- Generated provisioning preview in 34 seconds with planned creates for Container Apps environment, container apps, Redis, ACR, Cosmos DB, Application Insights, Key Vault, Log Analytics, Service Bus, and Storage.