# Azure AD App Registration for Teams Integration

## Step 1: Create App Registration

1. Navigate to Azure Portal > Azure Active Directory > App registrations
2. Click "New registration"
3. Configure:
   - Name: `KoreNet Teams Integration`
   - Supported account types: `Accounts in this organizational directory only`
   - Redirect URI: Leave blank (not needed for daemon app)
4. Click "Register"

## Step 2: Configure API Permissions

1. Go to "API permissions"
2. Click "Add a permission"
3. Select "Microsoft Graph"
4. Select "Application permissions"
5. Add the following permissions:
   - `ChannelMessage.Send` - Send channel messages
   - `Channel.ReadBasic.All` - Read channel basic info
   - `Team.ReadBasic.All` - Read team basic info
   - `User.Read.All` - Read user profiles (for actor resolution)
6. Click "Grant admin consent for [tenant]"

## Step 3: Create Certificate (Recommended)

### Generate Certificate

```bash
# Generate private key and certificate
openssl req -x509 -newkey rsa:4096 \
  -keyout korenet-teams-key.pem \
  -out korenet-teams-cert.pem \
  -sha256 -days 365 \
  -subj "/CN=KoreNet Teams Integration"

# Convert to PFX for Azure
openssl pkcs12 -export \
  -out korenet-teams.pfx \
  -inkey korenet-teams-key.pem \
  -in korenet-teams-cert.pem
```

### Upload Certificate

1. Go to "Certificates & secrets"
2. Click "Certificates" tab
3. Click "Upload certificate"
4. Select the `.pem` or `.cer` file
5. Note the thumbprint for configuration

### Store in Key Vault

```bash
# Upload PFX to Key Vault
az keyvault certificate import \
  --vault-name korenet-kv \
  --name korenet-teams-cert \
  --file korenet-teams.pfx
```

## Step 4: Create Client Secret (Alternative)

If not using certificate authentication:

1. Go to "Certificates & secrets"
2. Click "Client secrets" tab
3. Click "New client secret"
4. Set description and expiration
5. Copy the secret value immediately (shown only once)
6. Store in Key Vault:

```bash
az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-client-secret \
  --value "<secret-value>"
```

## Step 5: Note Configuration Values

Record the following values for deployment:

| Value | Location | Key Vault Secret |
|-------|----------|------------------|
| Application (client) ID | Overview page | teams-client-id |
| Directory (tenant) ID | Overview page | teams-tenant-id |
| Certificate thumbprint | Certificates tab | teams-cert-thumbprint |

## Step 6: Configure Key Vault Secrets

```bash
# Store tenant ID
az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-tenant-id \
  --value "<tenant-id>"

# Store client ID
az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-client-id \
  --value "<client-id>"

# Store certificate thumbprint
az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-cert-thumbprint \
  --value "<thumbprint>"

# Generate and store card HMAC secret
az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-card-hmac-secret \
  --value "$(openssl rand -base64 32)"
```

## Step 7: Create Kubernetes Secrets

```bash
# Create teams-secrets in cluster
kubectl create secret generic teams-secrets \
  --namespace korenet \
  --from-literal=tenant-id="$(az keyvault secret show --vault-name koreconfigsa --name teams-tenant-id --query value -o tsv)" \
  --from-literal=client-id="$(az keyvault secret show --vault-name koreconfigsa --name teams-client-id --query value -o tsv)" \
  --from-literal=cert-thumbprint="$(az keyvault secret show --vault-name koreconfigsa --name teams-cert-thumbprint --query value -o tsv)" \
  --from-literal=card-hmac-secret="$(az keyvault secret show --vault-name koreconfigsa --name teams-card-hmac-secret --query value -o tsv)"
```

## Verification

Test the app registration by acquiring a token:

```bash
# Get access token
curl -X POST "https://login.microsoftonline.com/<tenant-id>/oauth2/v2.0/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "client_id=<client-id>" \
  -d "scope=https://graph.microsoft.com/.default" \
  -d "client_secret=<client-secret>" \
  -d "grant_type=client_credentials"
```

A successful response will include an `access_token`.

## Step 8: Configure RBAC Groups in Azure AD

Create the following Azure AD security groups for RBAC:

### Create Groups

```bash
# Create Treasury Exec Approvers group
az ad group create \
  --display-name "Treasury Exec Approvers" \
  --mail-nickname "treasury-exec-approvers" \
  --description "KoreNet Treasury Executive approvers for dual-control workflows"

# Create Compliance Exec Approvers group
az ad group create \
  --display-name "Compliance Exec Approvers" \
  --mail-nickname "compliance-exec-approvers" \
  --description "KoreNet Compliance Executive approvers for dual-control workflows"

# Create KoreNet Ops Operators group
az ad group create \
  --display-name "KoreNet Ops Operators" \
  --mail-nickname "korenet-ops-operators" \
  --description "KoreNet Operations team members"

# Create Sentinel Users group
az ad group create \
  --display-name "Sentinel Users" \
  --mail-nickname "sentinel-users" \
  --description "KoreNet Sentinel execution users"
```

### Note Group Object IDs

Record the Object IDs for each group:

```bash
# Get group IDs
az ad group show --group "Treasury Exec Approvers" --query id -o tsv
az ad group show --group "Compliance Exec Approvers" --query id -o tsv
az ad group show --group "KoreNet Ops Operators" --query id -o tsv
az ad group show --group "Sentinel Users" --query id -o tsv
```

### Store Group IDs in Key Vault

```bash
az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-group-treasury-exec \
  --value "<treasury-exec-group-id>"

az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-group-compliance-exec \
  --value "<compliance-exec-group-id>"

az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-group-operators \
  --value "<operators-group-id>"

az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-group-sentinel \
  --value "<sentinel-group-id>"
```

## Step 9: Configure App Roles (Optional)

For fine-grained RBAC, configure app roles in the app manifest:

1. Go to App registrations > KoreNet Teams Integration > App roles
2. Create the following roles:

| Display Name | Value | Description |
|--------------|-------|-------------|
| Treasury Approver | APPROVER_TREASURY | Can approve treasury-related actions |
| Compliance Approver | APPROVER_COMPLIANCE | Can approve compliance-related actions |
| Operator | OPERATOR | Can create cases, run traces, escalate |
| Sentinel Executor | SENTINEL_EXECUTOR | Can execute Sentinel actions after approval |

3. Assign users/groups to roles via Enterprise Applications

## Step 10: Configure Bot Framework (Optional)

If using Teams Bot for interactive commands:

### Create Bot Registration

1. Navigate to Azure Portal > Create a resource > Azure Bot
2. Configure:
   - Bot handle: `korenet-teams-bot`
   - Subscription: Select your subscription
   - Resource group: `korenet-rg`
   - Pricing tier: Standard
   - Microsoft App ID: Use existing app registration (from Step 1)
3. Click "Create"

### Configure Bot Channels

1. Go to the Bot resource > Channels
2. Click "Microsoft Teams"
3. Accept the terms of service
4. Configure messaging endpoint: `https://api.korenet.cloud/integrations/teams/bot/messages`

### Store Bot Configuration

```bash
az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-bot-app-id \
  --value "<bot-app-id>"

az keyvault secret set \
  --vault-name koreconfigsa \
  --name teams-bot-app-secret \
  --value "<bot-app-secret>"
```

## Troubleshooting

### Common Issues

1. **Permission Denied**: Ensure admin consent has been granted for all API permissions
2. **Token Acquisition Failed**: Verify client ID and secret/certificate are correct
3. **Channel Message Failed**: Ensure the app has been added to the Teams team
4. **RBAC Evaluation Failed**: Verify group memberships and group IDs in configuration

### Useful Commands

```bash
# List app permissions
az ad app permission list --id <client-id>

# Check group membership
az ad group member check --group "<group-name>" --member-id "<user-object-id>"

# Get app details
az ad app show --id <client-id>

# Test Graph API access
curl -X GET "https://graph.microsoft.com/v1.0/teams" \
  -H "Authorization: Bearer <access-token>"
```
