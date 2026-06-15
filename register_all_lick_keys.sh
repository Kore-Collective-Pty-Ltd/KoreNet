#!/bin/bash

echo "🔐 Registering all LICK keys with Universal LICK format..."
echo ""

# Array of signer IDs and their corresponding key names
declare -A LICK_KEYS=(
    ["bryan-maiden"]="bryan-maiden-lick-key"
    ["aiman"]="aiman-lick-key"
    ["corne-kotze"]="corne-kotze-lick-key"
    ["dan-superman"]="dan-superman-lick-key"
    ["thabiso-mokoena"]="thabiso-mokoena-lick-key"
)

# Also register the main LICK keys
echo "📋 Step 1: Registering main LICK keys..."
echo ""

# Register KORE-LICK-HMAC-KEY as default
echo "  ✓ Registering KORE-LICK-HMAC-KEY as LICK-KEY-DEFAULT..."
KORE_LICK_KEY=$(az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query value -o tsv)
az keyvault secret set --vault-name koreconfigsa --name LICK-KEY-DEFAULT --value "$KORE_LICK_KEY" --output none
echo "    ✅ LICK-KEY-DEFAULT registered"
echo ""

# Register LICK-HMAC-KEY as system
echo "  ✓ Registering LICK-HMAC-KEY as LICK-KEY-SYSTEM..."
LICK_HMAC_KEY=$(az keyvault secret show --vault-name koreconfigsa --name LICK-HMAC-KEY --query value -o tsv)
az keyvault secret set --vault-name koreconfigsa --name LICK-KEY-SYSTEM --value "$LICK_HMAC_KEY" --output none
echo "    ✅ LICK-KEY-SYSTEM registered"
echo ""

echo "📋 Step 2: Registering individual signer LICK keys..."
echo ""

# Register each signer's LICK key
for SIGNER_ID in "${!LICK_KEYS[@]}"; do
    KEY_NAME="${LICK_KEYS[$SIGNER_ID]}"
    UNIVERSAL_NAME="LICK-KEY-${SIGNER_ID^^}"  # Convert to uppercase
    UNIVERSAL_NAME="${UNIVERSAL_NAME//-/_}"    # Replace hyphens with underscores
    UNIVERSAL_NAME="${UNIVERSAL_NAME//_/-}"    # Convert back to hyphens for consistency
    
    echo "  ✓ Registering $KEY_NAME as $UNIVERSAL_NAME..."
    
    # Get the key value
    KEY_VALUE=$(az keyvault secret show --vault-name koreconfigsa --name "$KEY_NAME" --query value -o tsv 2>/dev/null)
    
    if [ -n "$KEY_VALUE" ]; then
        # Store with Universal LICK format
        az keyvault secret set --vault-name koreconfigsa --name "$UNIVERSAL_NAME" --value "$KEY_VALUE" --output none
        echo "    ✅ $UNIVERSAL_NAME registered (key: ${KEY_VALUE:0:20}...)"
    else
        echo "    ⚠️  Failed to retrieve $KEY_NAME"
    fi
    echo ""
done

echo ""
echo "================================================================================================"
echo "✅ ALL LICK KEYS REGISTERED WITH UNIVERSAL LICK FORMAT"
echo "================================================================================================"
echo ""
echo "Registered keys:"
az keyvault secret list --vault-name koreconfigsa --query "[?starts_with(name, 'LICK-KEY-')].name" -o tsv | sort
echo ""
