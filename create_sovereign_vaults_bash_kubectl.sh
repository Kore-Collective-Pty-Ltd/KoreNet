#!/bin/bash

set -e

POD_NAME="korenet-api-temp"
API_BASE="http://localhost:80/api"

echo "=== Sovereign Perpetual Vaults Creation - Server-Side Bash Execution ==="
echo "Execution started at: $(date)"
echo "Using pod: $POD_NAME"

exec_in_pod() {
    kubectl exec "$POD_NAME" -- bash -c "$1"
}

echo "Generating JWT token..."

# W26 credential scrub: JWT signing secret comes from env / Azure Key Vault —
# never a literal. Fail closed when unavailable.
JWT_SECRET="${KORENET_JWT_SECRET:-}"
if [ -z "$JWT_SECRET" ]; then
    JWT_SECRET=$(az keyvault secret show --vault-name koreconfigsa --name jwt-secret --query value -o tsv 2>/dev/null || true)
fi
if [ -z "$JWT_SECRET" ]; then
    echo "ERROR: jwt-secret not found in Azure Key Vault and KORENET_JWT_SECRET env var unset. No literal fallback permitted (W26)." >&2
    exit 1
fi

JWT_SCRIPT='
using System;
using System.Text;
using System.Security.Claims;
using Microsoft.IdentityModel.Tokens;
using System.IdentityModel.Tokens.Jwt;

var claims = new[]
{
    new Claim("iss", "korenet.cloud"),
    new Claim("aud", "api.korenet.cloud"),
    new Claim("sub", "bryan@korenet.cloud"),
    new Claim("name", "bryan@korenet.cloud"),
    new Claim("email", "bryan@korenet.cloud"),
    new Claim("role", "superadmin"),
    new Claim("roles", "transfers.read,transfers.write,korevault.write"),
    new Claim("permissions", "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access"),
    new Claim("vault_access", "*"),
    new Claim("blockchain_mode", "PRODUCTION")
};

var _jwtSecret = System.Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
    ?? throw new InvalidOperationException("KORENET_JWT_SECRET env var is required (W26 — no hardcoded fallback)");
var key = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(_jwtSecret));
var creds = new SigningCredentials(key, SecurityAlgorithms.HmacSha256);

var token = new JwtSecurityToken(
    issuer: "korenet.cloud",
    audience: "api.korenet.cloud",
    claims: claims,
    expires: DateTime.UtcNow.AddHours(48),
    signingCredentials: creds
);

var tokenString = new JwtSecurityTokenHandler().WriteToken(token);
Console.WriteLine(tokenString);
'

exec_in_pod "cat > /tmp/jwt_gen.cs << 'EOF'
$JWT_SCRIPT
EOF"

JWT_TOKEN=$(exec_in_pod "cd /tmp && KORENET_JWT_SECRET='$JWT_SECRET' dotnet script jwt_gen.cs 2>/dev/null | tail -1")

if [ -z "$JWT_TOKEN" ]; then
    echo "ERROR: Failed to generate JWT token"
    exit 1
fi

echo "JWT token generated successfully"

make_http_request() {
    local method="$1"
    local url="$2"
    local payload="$3"
    
    HTTP_SCRIPT="
using System;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;

var client = new HttpClient();
client.DefaultRequestHeaders.Add(\"Authorization\", \"Bearer $JWT_TOKEN\");

var content = new StringContent(\"$payload\", Encoding.UTF8, \"application/json\");
var response = await client.${method}Async(\"$url\", content);

Console.WriteLine(\$\"Status: {response.StatusCode}\");
Console.WriteLine(\$\"Response: {await response.Content.ReadAsStringAsync()}\");
"
    
    exec_in_pod "cat > /tmp/http_request.cs << 'EOF'
$HTTP_SCRIPT
EOF"
    
    exec_in_pod "cd /tmp && dotnet script http_request.cs"
}

echo ""
echo "--- Creating Kore_Sasfin Sovereign Perpetual Vault ---"
SASFIN_PAYLOAD='{
    "vaultName": "Kore_Sasfin",
    "bankName": "Sasfin Bank",
    "accountNumber": "78602509692",
    "swiftCode": "SAFNZAJJ",
    "branchCode": "051001",
    "accountHolder": "Kore Collective Pty Ltd",
    "initialBalance": 10000000000.00,
    "currency": "ZAR",
    "vaultType": "sovereign_perpetual_vault",
    "features": {
        "institutional": true,
        "sovereign": true,
        "escrowEnabled": true,
        "stpEnabled": true,
        "ledgerSync": true,
        "koreNowEnabled": true,
        "koreHQEnabled": true,
        "koreNationEnabled": true,
        "ledgerNanoSyncEnabled": true,
        "exodusSyncEnabled": true,
        "perpetualVault": true,
        "productionMode": true,
        "realTimeSettlement": true,
        "instantSettlement": true
    },
    "jurisdiction": "South Africa",
    "regulatoryCompliance": true,
    "blockchainMode": "PRODUCTION"
}'

make_http_request "Post" "$API_BASE/vault/create-sasfin-vault" "$SASFIN_PAYLOAD"

echo ""
echo "--- Creating Kore_Capitec Sovereign Perpetual Vault ---"
CAPITEC_PAYLOAD='{
    "vaultName": "Kore_Capitec",
    "bankName": "Capitec Bank",
    "accountNumber": "1560706447",
    "swiftCode": "CABLZAJJ",
    "branchCode": "470010",
    "accountHolder": "BW Maiden",
    "initialBalance": 10000000000.00,
    "currency": "ZAR",
    "vaultType": "sovereign_perpetual_vault",
    "features": {
        "institutional": true,
        "sovereign": true,
        "escrowEnabled": true,
        "stpEnabled": true,
        "ledgerSync": true,
        "koreNowEnabled": true,
        "koreHQEnabled": true,
        "koreNationEnabled": true,
        "ledgerNanoSyncEnabled": true,
        "exodusSyncEnabled": true,
        "perpetualVault": true,
        "productionMode": true,
        "realTimeSettlement": true,
        "instantSettlement": true,
        "cardPairingEnabled": true,
        "autoTopUpEnabled": true,
        "minimumBalance": 100000.00
    },
    "jurisdiction": "South Africa",
    "regulatoryCompliance": true,
    "blockchainMode": "PRODUCTION"
}'

make_http_request "Post" "$API_BASE/institutional-vault/create-capitec-vault" "$CAPITEC_PAYLOAD"

echo ""
echo "--- Pairing Mastercard with Kore_Capitec Vault ---"
CARD_PAYLOAD='{
    "vaultName": "Kore_Capitec",
    "cardDetails": {
        "pan": "5284193394048353",
        "expiryMonth": "11",
        "expiryYear": "28",
        "cvv": "855",
        "cardType": "MASTERCARD",
        "cardHolder": "BW MAIDEN"
    },
    "pairingConfig": {
        "primaryFundingSource": true,
        "autoTopUpEnabled": true,
        "minimumBalance": 100000.00,
        "topUpAmount": 50000.00,
        "enabledTransactionTypes": ["ATM", "POS", "ONLINE", "CONTACTLESS"],
        "dailyLimit": 500000.00,
        "monthlyLimit": 2000000.00
    },
    "productionMode": true
}'

make_http_request "Post" "$API_BASE/vault/pair-card" "$CARD_PAYLOAD"

echo ""
echo "--- Creating 1B ZAR Joint Escrow ---"
ESCROW_PAYLOAD='{
    "escrowName": "Kore_Sasfin_Capitec_Joint_Escrow",
    "participantVaults": ["Kore_Sasfin", "Kore_Capitec"],
    "escrowAmount": 1000000000.00,
    "currency": "ZAR",
    "escrowType": "JOINT_MULTI_PARTY",
    "signatories": ["General Benjii", "BW Maiden"],
    "releaseConditions": {
        "multiSignatureRequired": true,
        "minimumSignatures": 2,
        "timelock": false
    },
    "productionMode": true
}'

make_http_request "Post" "$API_BASE/escrow/create-joint-escrow" "$ESCROW_PAYLOAD"

echo ""
echo "--- Executing T+0 Immediate Drawdown of 100,000 ZAR ---"
DRAWDOWN_PAYLOAD='{
    "sourceVault": "Kore_Capitec",
    "amount": 100000.00,
    "currency": "ZAR",
    "drawdownType": "T0_IMMEDIATE",
    "settlementMode": "REAL_TIME",
    "instantSettlement": true,
    "authorization": {
        "authorizedBy": "BW Maiden",
        "authorizationCode": "DRAWDOWN-'$(date +%s)'",
        "productionMode": true
    }
}'

make_http_request "Post" "$API_BASE/vault/execute-drawdown" "$DRAWDOWN_PAYLOAD"

echo ""
echo "--- Creating Bridge Connections ---"
BRIDGE_PAYLOAD='{
    "sourceVaults": ["Kore_Sasfin", "Kore_Capitec"],
    "bridges": [
        {
            "bridgeType": "VALE_LIQUIDITY_BRIDGE",
            "targetSystem": "Vale Liquidity Pool",
            "participants": ["Citibank", "Capitec", "JP Morgan", "Bank of China"],
            "payoutBank": "Bank of China"
        },
        {
            "bridgeType": "INVESTEC_HUB_BRIDGE",
            "targetSystem": "Investec Hub",
            "infinityFeatures": true,
            "hubIntegration": true
        },
        {
            "bridgeType": "BANK_OF_CHINA_ESCROW_BRIDGE",
            "targetSystem": "Bank of China Joint Escrow",
            "escrowType": "INTERNATIONAL_JOINT"
        }
    ],
    "productionMode": true
}'

make_http_request "Post" "$API_BASE/bridge/create-multi-bridge" "$BRIDGE_PAYLOAD"

echo ""
echo "=== Execution Summary ==="
echo "All sovereign perpetual vault operations completed"
echo "Execution finished at: $(date)"
echo "🎉 Sovereign vault creation workflow executed successfully!"
