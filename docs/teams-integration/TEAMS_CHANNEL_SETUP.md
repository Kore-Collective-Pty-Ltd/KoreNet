# Teams Channel Setup Guide

## Step 1: Create Team

1. Open Microsoft Teams
2. Click "Join or create a team"
3. Click "Create team"
4. Select "From scratch"
5. Select "Private" (recommended for ops)
6. Name: `KoreNet Operations`
7. Description: `KoreNet operational alerts, approvals, and bank escalations`

## Step 2: Get Team ID

### Using Graph Explorer

1. Go to https://developer.microsoft.com/graph/graph-explorer
2. Sign in with your organizational account
3. Run query: `GET https://graph.microsoft.com/v1.0/me/joinedTeams`
4. Find your team and note the `id` field

### Using PowerShell

```powershell
Connect-MicrosoftTeams
Get-Team -DisplayName "KoreNet Operations" | Select-Object GroupId
```

## Step 3: Create Channels

Create the following channels in the KoreNet Operations team:

| Channel Name | Description | Privacy |
|--------------|-------------|---------|
| korenet-ops | General operations alerts | Standard |
| korenet-treasury | Treasury notifications | Private |
| korenet-compliance | Compliance notifications | Private |
| bank-escalations | General bank escalations | Standard |
| bank-escalations-fnb | FNB specific escalations | Standard |
| bank-escalations-capitec | Capitec specific escalations | Standard |
| bank-escalations-absa | ABSA specific escalations | Standard |
| bank-escalations-standardbank | Standard Bank escalations | Standard |
| bank-escalations-nedbank | Nedbank specific escalations | Standard |

## Step 4: Get Channel IDs

### Using Graph Explorer

```
GET https://graph.microsoft.com/v1.0/teams/{team-id}/channels
```

### Using PowerShell

```powershell
$team = Get-Team -DisplayName "KoreNet Operations"
Get-TeamChannel -GroupId $team.GroupId | Select-Object DisplayName, Id
```

## Step 5: Configure Channel Permissions

### Treasury Channel (Private)

1. Click on "korenet-treasury" channel
2. Click "..." > "Manage channel"
3. Add members:
   - Treasury Exec Approvers group
   - KoreNet Ops Operators group

### Compliance Channel (Private)

1. Click on "korenet-compliance" channel
2. Click "..." > "Manage channel"
3. Add members:
   - Compliance Exec Approvers group
   - KoreNet Ops Operators group

## Step 6: Store Channel IDs

Store the channel IDs in your configuration:

```yaml
# values.yaml
teams-integration:
  teams:
    graph:
      teamId: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      channels:
        ops: "19:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx@thread.tacv2"
        treasury: "19:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx@thread.tacv2"
        compliance: "19:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx@thread.tacv2"
        bankEscalations: "19:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx@thread.tacv2"
        fnb: "19:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx@thread.tacv2"
        capitec: "19:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx@thread.tacv2"
        absa: "19:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx@thread.tacv2"
        standardbank: "19:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx@thread.tacv2"
        nedbank: "19:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx@thread.tacv2"
```

## Step 7: Install Teams App (Optional)

If using a custom Teams bot:

1. Go to Teams Admin Center
2. Navigate to "Teams apps" > "Manage apps"
3. Click "Upload new app"
4. Upload your app manifest (manifest.json)
5. Approve the app for your organization

## Verification

Test channel access by posting a test message:

```bash
# Using Graph API
curl -X POST "https://graph.microsoft.com/v1.0/teams/{team-id}/channels/{channel-id}/messages" \
  -H "Authorization: Bearer {access-token}" \
  -H "Content-Type: application/json" \
  -d '{
    "body": {
      "content": "Test message from KoreNet Teams Integration"
    }
  }'
```

A successful response will return the created message with a `201 Created` status.
