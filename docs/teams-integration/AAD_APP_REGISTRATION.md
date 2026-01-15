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
