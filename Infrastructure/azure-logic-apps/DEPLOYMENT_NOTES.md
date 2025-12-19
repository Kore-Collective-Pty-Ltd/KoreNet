# GAPA Release Logic App - Deployment Notes

## Version: 7.7.77.7.7

## Overview

This document provides deployment instructions for the Global GAPA Release Logic App workflow. The workflow provides an HTTP-triggered Azure Logic App that executes the same GAPA release operations as the Sentinel trigger.

## Prerequisites

1. Azure subscription with Logic Apps enabled
2. Azure Key Vault (korenet-kv) with required secrets
3. Azure Application Insights for logging
4. Managed Identity configured for the Logic App
5. KoreNet API deployed and accessible

## Deployment Steps

### 1. Create Logic App Resource

```bash
az logic workflow create \
  --resource-group korenetprod \
  --name gapa-release-workflow \
  --location westeurope \
  --definition @gapa-release-workflow.json
```

### 2. Configure Managed Identity

Enable System-assigned Managed Identity for the Logic App:

```bash
az logic workflow identity assign \
  --resource-group korenetprod \
  --name gapa-release-workflow \
  --system-assigned
```

### 3. Grant Key Vault Access

Grant the Logic App's Managed Identity access to Azure Key Vault:

```bash
LOGIC_APP_PRINCIPAL_ID=$(az logic workflow show \
  --resource-group korenetprod \
  --name gapa-release-workflow \
  --query identity.principalId -o tsv)

az keyvault set-policy \
  --name korenet-kv \
  --object-id $LOGIC_APP_PRINCIPAL_ID \
  --secret-permissions get list
```

### 4. Configure Application Insights

Set the Application Insights instrumentation key as a parameter:

```bash
az logic workflow update \
  --resource-group korenetprod \
  --name gapa-release-workflow \
  --set parameters.appInsightsInstrumentationKey.value="@Microsoft.KeyVault(SecretUri=https://koreconfigsa.vault.azure.net/secrets/AppInsights-InstrumentationKey)"
```

### 5. Configure API Base URL

Update the GAPA API base URL parameter:

```bash
az logic workflow update \
  --resource-group korenetprod \
  --name gapa-release-workflow \
  --set parameters.gapaApiBaseUrl.value="https://api.korenet.cloud"
```

## Required Secrets in Key Vault

The following secrets must be configured in Azure Key Vault (koreconfigsa):

| Secret Name | Description |
|-------------|-------------|
| AppInsights-InstrumentationKey | Application Insights instrumentation key |
| GAPA-API-Key | API key for GAPA service authentication |

## API Endpoints Required

The Logic App calls the following KoreNet API endpoints:

| Endpoint | Method | Description |
|----------|--------|-------------|
| /api/ops/gapa/{id}/status | GET | Check idempotency status |
| /api/ops/gapa/patch/governance | POST | Execute governance patch |
| /api/ops/gapa/patch/attribution | POST | Execute attribution patch |
| /api/ops/gapa/patch/posting | POST | Execute posting patch |
| /api/ops/gapa/patch/correspondent-ack | POST | Execute correspondent ack patch |
| /api/ops/gapa/patch/utilisation | POST | Execute utilisation patch |
| /api/ops/gapa/enforce/final-state | POST | Enforce final state |
| /api/ops/gapa/{id}/lock | POST | Lock trigger and confirm |

## Response Codes

| Status Code | Status | Description |
|-------------|--------|-------------|
| 200 | RELEASE_CONFIRMED | GAPA release completed successfully |
| 409 | ALREADY_PROCESSED | This GAPA release has already been processed |
| 400 | VALIDATION_ERROR | Input validation failed |
| 500 | INTERNAL_ERROR | Internal processing error |

## Monitoring

### Application Insights Queries

Query GAPA release events:

```kusto
customEvents
| where name == "GAPA_Release_Workflow"
| project timestamp, customDimensions.globalOperationId, customDimensions.traceId
| order by timestamp desc
```

### Logic App Run History

Monitor workflow runs in Azure Portal:
1. Navigate to Logic Apps > gapa-release-workflow
2. Click "Runs history" to view execution history
3. Click individual runs to see action-by-action execution

## Security Considerations

1. **Managed Identity**: Always use Managed Identity for authentication to Azure services
2. **Key Vault**: Store all secrets in Azure Key Vault, never in workflow parameters
3. **Network Security**: Consider using Private Endpoints for Key Vault and API access
4. **RBAC**: Apply least-privilege access to the Logic App's Managed Identity

## Troubleshooting

### Common Issues

1. **409 Conflict Response**: The operation has already been processed. Check the `previousConfirmationHash` in the response.

2. **Authentication Failures**: Verify Managed Identity is enabled and has proper Key Vault access.

3. **API Timeout**: Increase the HTTP action timeout in the workflow definition.

4. **Missing Secrets**: Verify all required secrets exist in Key Vault.

## Contact

For support, contact the KoreNet Treasury Operations team.

---

**Document Version**: 7.7.77.7.7
**Last Updated**: 2025-12-19
**Author**: KoreNet Global GAPA Suite
