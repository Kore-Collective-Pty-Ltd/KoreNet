#!/bin/bash
set -e

# Generate JWT token
echo "Generating superadmin JWT token..."
KORENET_PROD_TOKEN=$(python3 << 'EOF'
import jwt
import time
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
payload = {
    "sub": "superadmin",
    "email": "bryan@korenet.cloud",
    "roles": "superadmin,korevault.write,transfers.read,transfers.write,vault:create,transfer:execute,blockchain:production,vault_admin:access",
    "iat": int(time.time()),
    "exp": int(time.time()) + (24 * 3600),
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud"
}
print(jwt.encode(payload, JWT_SECRET, algorithm="HS256"))
EOF
)

# Export environment variables
export KORENET_PROD_TOKEN
if [ -z "$KORE_LICK_HMAC_KEY" ]; then
  echo "ERROR: KORE_LICK_HMAC_KEY environment variable must be set." >&2
  exit 1
fi
export KORE_LICK_HMAC_KEY

echo "Token generated: ${KORENET_PROD_TOKEN:0:50}..."
echo "LICK key set: ${KORE_LICK_HMAC_KEY:0:20}..."
echo ""

# Execute dual payment script
python3 execute_dual_payment_with_superadmin_override.py
