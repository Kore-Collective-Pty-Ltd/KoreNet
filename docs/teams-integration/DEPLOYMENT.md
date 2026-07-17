# Microsoft Teams Integration Deployment Guide

## Overview

This document provides deployment instructions for the KoreNet Microsoft Teams Integration service, which enables:
- Ops visibility through Teams alerts and threaded case updates
- Approvals and command control via Teams Bot and Adaptive Cards
- Bank escalation pipeline with evidence pack generation, routing, approvals, and Sentinel execution

## Prerequisites

### Azure AD App Registration

1. Register a new Azure AD application in the Azure Portal
2. Configure the following API permissions:
   - Microsoft Graph: `ChannelMessage.Send`, `Channel.ReadBasic.All`, `Team.ReadBasic.All`
   - User.Read (delegated)
3. Generate a client certificate or secret for authentication
4. Note the following values:
   - Tenant ID
   - Client ID
   - Certificate thumbprint (if using certificate auth)

### Azure AD Groups

Create the following Azure AD groups for RBAC:
- "Treasury Exec Approvers" - Maps to APPROVER_TREASURY role
- "Compliance Exec Approvers" - Maps to APPROVER_COMPLIANCE role
- "KoreNet Ops Operators" - Maps to OPERATOR role
- "Sentinel Users" - Maps to SENTINEL_EXECUTOR role

### Teams Configuration

1. Create a Team for KoreNet operations
2. Create the following channels:
   - #korenet-ops
   - #korenet-treasury
   - #korenet-compliance
   - #bank-escalations
   - #bank-escalations-fnb
   - #bank-escalations-capitec
   - #bank-escalations-absa
   - #bank-escalations-standardbank
   - #bank-escalations-nedbank

3. Note the Team ID and Channel IDs for configuration

### Azure Key Vault Secrets

Store the following secrets in Azure Key Vault (koreconfigsa):

| Secret Name | Description |
|-------------|-------------|
| teams-tenant-id | Azure AD Tenant ID |
| teams-client-id | Azure AD App Client ID |
| teams-cert-thumbprint | Certificate thumbprint for Graph API auth |
| teams-card-hmac-secret | HMAC secret for card token signing |
| teams-bot-app-id | Bot Framework App ID |
| teams-bot-secret | Bot Framework App Secret |

## Helm Deployment

### Enable Teams Integration

Update your values.yaml to enable the teams-integration chart:

```yaml
teams-integration:
  enabled: true
  teams:
    graph:
      tenantId: "<from-keyvault>"
      clientId: "<from-keyvault>"
      certThumbprint: "<from-keyvault>"
      teamId: "<your-team-id>"
      channels:
        ops: "<channel-id>"
        treasury: "<channel-id>"
        compliance: "<channel-id>"
        bankEscalations: "<channel-id>"
        fnb: "<channel-id>"
        capitec: "<channel-id>"
        absa: "<channel-id>"
        standardbank: "<channel-id>"
        nedbank: "<channel-id>"
```

### Deploy

```bash
helm upgrade --install korenet ./Infrastructure/helm/korenet-umbrella \
  -n korenet \
  --set teams-integration.enabled=true
```

## Configuration Reference

### TeamsOptions

| Key | Description | Default |
|-----|-------------|---------|
| Teams:Graph:TenantId | Azure AD Tenant ID | - |
| Teams:Graph:ClientId | Azure AD App Client ID | - |
| Teams:Graph:CertThumbprint | Certificate thumbprint | - |
| Teams:Graph:TeamId | Teams Team ID | - |
| Teams:Graph:Channels:* | Channel IDs | - |
| Teams:Bot:AppId | Bot Framework App ID | - |
| Teams:Bot:MessagingEndpoint | Bot messaging endpoint | https://teams-bot.korenet.cloud/api/messages |
| Teams:Approval:RequiredApprovers | Number of required approvers | 2 |
| Teams:Approval:ExpirationMinutes | Approval expiration time | 60 |
| Teams:Lick:BaseUrl | LICK service URL | https://lick.korenet.cloud |
| Teams:Lick:TimeoutSeconds | LICK request timeout | 30 |
| Teams:Storage:EscalationPackContainer | Blob container for packs | escalation-packs |
| Teams:ServiceBus:EventsTopicName | Service Bus topic | korenet-events |
| Teams:ServiceBus:TeamsSubscriptionName | Subscription name | teams-integration |
| Teams:ServiceBus:CasesQueueName | Cases queue name | teams-cases |
| Teams:CardSecurity:TokenTtlSeconds | Card token TTL | 3600 |

### TeamsRbacOptions

| Key | Description | Default |
|-----|-------------|---------|
| TeamsRbac:GroupMappings:TreasuryExecApprovers | Treasury group name | Treasury Exec Approvers |
| TeamsRbac:GroupMappings:ComplianceExecApprovers | Compliance group name | Compliance Exec Approvers |
| TeamsRbac:GroupMappings:KorenetOpsOperators | Operators group name | KoreNet Ops Operators |
| TeamsRbac:GroupMappings:SentinelUsers | Sentinel group name | Sentinel Users |

## API Endpoints

### Events
- `POST /integrations/teams/events` - Process KoreNet events

### Bot Messages
- `POST /integrations/teams/bot/messages` - Process bot messages

### Actions
- `POST /integrations/teams/actions/approve` - Approve action
- `POST /integrations/teams/actions/reject` - Reject action
- `POST /integrations/teams/actions/execute` - Execute Sentinel action

### Commands
- `POST /integrations/teams/commands/trace` - Generate trace pack
- `POST /integrations/teams/commands/escalate` - Escalate to bank
- `POST /integrations/teams/commands/release` - Request release approval

### Queries
- `GET /integrations/teams/packs/{caseId}` - Get escalation pack
- `GET /integrations/teams/cases/{caseId}` - Get case details
- `GET /integrations/teams/cases/{caseId}/audit` - Get audit logs

## Bot Commands

| Command | Description | Required Role |
|---------|-------------|---------------|
| /trace <kore_id\|uetr\|trn> | Generate trace pack | OPERATOR |
| /escalate <bank> <kore_id\|uetr\|trn> | Escalate to bank | OPERATOR |
| /release <kore_id\|uetr\|trn> | Request release | OPERATOR |
| /case <case_id> | View case details | Any |

## Operational Runbook: "Received but not posted"

### Scenario
Transaction shows RECEIVED/CREDITED status but POSTED/VISIBLE/SPENDABLE is missing beyond threshold.

### Steps

1. **Detection**: Sentinel-inbound-worker detects limbo state and publishes PAYMENT.LIMBO_DETECTED event

2. **Case Creation**: Teams integration creates case thread in appropriate bank channel

3. **Trace**: Operator runs `/trace <uetr>` to generate evidence pack

4. **Escalation**: Operator runs `/escalate <bank> <uetr>` to route pack to bank technician

5. **Approval**: Treasury Exec and Compliance Exec approve release via Adaptive Card

6. **Execution**: Sentinel user executes release with LICK signature verification

7. **Resolution**: System posts resolution update when funds reach SPENDABLE state

## Troubleshooting

### Card Token Validation Failures
- Check that card HMAC secret is correctly configured
- Verify token has not expired (default 1 hour TTL)
- Ensure nonce has not been replayed

### LICK Signature Verification Failures
- Verify LICK service is accessible at configured URL
- Check actor identity matches Sentinel user
- Verify action hash matches request payload

### Approval Not Completing
- Ensure both Treasury and Compliance approvers have approved
- Check that approvers are in correct Azure AD groups
- Verify approval has not expired

## Security Considerations

- Never post secrets or sensitive PII into Teams
- Account numbers are redacted (last-4 only)
- All actions are audited in TeamsAuditLog
- Card tokens are signed and expire after configured TTL
- LICK signatures are required for Sentinel execution
