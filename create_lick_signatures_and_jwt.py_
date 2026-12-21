#!/usr/bin/env python3
"""
KoreNet LICK Signature Generator & Azure Key Vault Integration
Creates LICK signatures for authorized signers and superadmin JWT
"""

import os
import sys
import json
import base64
import hashlib
import hmac
import secrets
import time
from datetime import datetime, timedelta, timezone
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
import jwt
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class KoreNetLICKGenerator:
    """Generate LICK (Legacy Identity Cryptographic Key) signatures for KoreNet"""

    def __init__(self):
        self.azure_vault_name = "koreconfigsa"
        self.azure_vault_uri = "https://koreconfigsa.vault.azure.net/"
        self.master_salt = b"KORENET_LICK_MASTER_SALT_2025_PRODUCTION"

    def generate_lick_signature(
        self, user_name: str, role: str, department: str = "OPERATIONS"
    ) -> dict:
        """Generate a LICK signature for a user"""

        # Create unique seed for this user
        user_seed = f"{user_name.upper()}_{role.upper()}_{department.upper()}_{int(time.time())}"

        # Generate cryptographic components
        raw_entropy = secrets.token_bytes(64)  # 512 bits of entropy
        user_salt = hashlib.sha256(f"{user_seed}_SALT".encode()).digest()

        # Derive LICK key using PBKDF2
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,  # 256-bit key
            salt=user_salt + self.master_salt,
            iterations=100000,
            backend=default_backend(),
        )

        lick_key = kdf.derive(raw_entropy)

        # Create signature components
        timestamp = int(time.time())
        signature_payload = f"LICK_{user_name.upper()}_{role}_{timestamp}".encode()

        # Generate HMAC signature
        lick_signature = hmac.new(
            lick_key, signature_payload, hashlib.sha256
        ).hexdigest()

        # Encode for storage
        lick_key_b64 = base64.b64encode(lick_key).decode()

        return {
            "user_name": user_name,
            "role": role,
            "department": department,
            "lick_key": lick_key_b64,
            "lick_signature": lick_signature,
            "timestamp": timestamp,
            "created_date": datetime.now(timezone.utc).isoformat(),
            "key_version": "LICK_v2.1",
            "azure_secret_name": f"lick-key-{user_name.lower().replace(' ', '-')}",
        }

    def generate_superadmin_jwt(
        self, duration_hours: int = 8760
    ) -> dict:  # 1 year default
        """Generate superadmin JWT token"""

        # JWT Secret Key
        jwt_secret = base64.b64encode(secrets.token_bytes(64)).decode()

        # JWT Payload
        payload = {
            "iss": "KoreNet-Production-Authority",
            "sub": "korenet-superadmin",
            "aud": "korenet-production-api",
            "exp": datetime.now(timezone.utc) + timedelta(hours=duration_hours),
            "iat": datetime.now(timezone.utc),
            "nbf": datetime.now(timezone.utc),
            "jti": f"superadmin-{secrets.token_hex(16)}",
            "scope": [
                "superadmin",
                "vault:admin",
                "transfer:execute",
                "system:configure",
                "audit:access",
                "compliance:override",
                "emergency:authorize",
            ],
            "role": "SUPERADMIN",
            "permissions": "*",
            "level": "MAXIMUM",
            "bypass_limits": True,
            "emergency_powers": True,
        }

        # Generate JWT
        jwt_token = jwt.encode(payload, jwt_secret, algorithm="HS256")

        return {
            "jwt_token": jwt_token,
            "jwt_secret": jwt_secret,
            "expires": payload["exp"].isoformat(),
            "duration_hours": duration_hours,
            "scope": payload["scope"],
            "azure_secret_name": "korenet-superadmin-jwt-secret",
        }

    def create_azure_key_vault_script(self, secrets_data: list) -> str:
        """Generate Azure CLI script to store secrets in Key Vault"""

        script_lines = [
            "#!/bin/bash",
            "# KoreNet LICK Signatures and JWT - Azure Key Vault Storage",
            f"# Generated: {datetime.now(timezone.utc).isoformat()}",
            "",
            "set -e",
            "",
            f'VAULT_NAME="{self.azure_vault_name}"',
            "",
            "echo '🔐 Storing KoreNet LICK signatures and JWT in Azure Key Vault...'",
            "",
        ]

        for secret in secrets_data:
            secret_name = secret["azure_secret_name"]
            secret_value = secret.get("lick_key") or secret.get("jwt_secret")
            user_name = secret.get("user_name", "SuperAdmin")

            script_lines.extend(
                [
                    f"echo 'Storing LICK key for {user_name}...'",
                    f"az keyvault secret set \\",
                    f'    --vault-name "$VAULT_NAME" \\',
                    f'    --name "{secret_name}" \\',
                    f'    --value "{secret_value}" \\',
                    f'    --description "LICK signature key for {user_name} - {secret.get("role", "SuperAdmin")}" \\',
                    f'    --tags role="{secret.get("role", "SuperAdmin")}" department="{secret.get("department", "SYSTEM")}" version="LICK_v2.1"',
                    "",
                    f"if [ $? -eq 0 ]; then",
                    f'    echo "✅ {user_name} LICK key stored successfully"',
                    f"else",
                    f'    echo "❌ Failed to store {user_name} LICK key"',
                    f"    exit 1",
                    f"fi",
                    "",
                ]
            )

        script_lines.extend(
            [
                "echo '✅ All LICK signatures and JWT stored in Azure Key Vault!'",
                f"echo 'Vault: {self.azure_vault_uri}'",
                "",
            ]
        )

        return "\n".join(script_lines)


def main():
    """Main execution"""

    print("🚀 KoreNet LICK Signature Generator & Azure Key Vault Integration")
    print("=" * 70)

    generator = KoreNetLICKGenerator()
    all_secrets = []

    # Define users to create LICK signatures for
    users = [
        {
            "name": "General Benjii",
            "role": "MILITARY_OPERATIONS",
            "department": "SECURITY",
        },
        {
            "name": "Corne Kotze",
            "role": "FINANCIAL_OPERATIONS",
            "department": "TREASURY",
        },
        {
            "name": "Thabiso Mokoena",
            "role": "COMPLIANCE_OFFICER",
            "department": "COMPLIANCE",
        },
        {
            "name": "Aiman Al-Khazaali",
            "role": "TECHNICAL_OPERATIONS",
            "department": "ENGINEERING",
        },
    ]

    print("\n🔐 GENERATING LICK SIGNATURES")
    print("-" * 40)

    # Generate LICK signatures for each user
    for user in users:
        print(f"\n👤 Creating LICK signature for {user['name']}...")

        lick_data = generator.generate_lick_signature(
            user["name"], user["role"], user["department"]
        )

        all_secrets.append(lick_data)

        print(f"   ✅ Role: {lick_data['role']}")
        print(f"   ✅ Department: {lick_data['department']}")
        print(f"   ✅ LICK Key: {lick_data['lick_key'][:20]}...")
        print(f"   ✅ Signature: {lick_data['lick_signature'][:16]}...")
        print(f"   ✅ Azure Secret: {lick_data['azure_secret_name']}")

    print("\n🔑 GENERATING SUPERADMIN JWT")
    print("-" * 40)

    # Generate superadmin JWT
    jwt_data = generator.generate_superadmin_jwt(duration_hours=8760)  # 1 year
    all_secrets.append(jwt_data)

    print(f"   ✅ JWT Token: {jwt_data['jwt_token'][:50]}...")
    print(f"   ✅ JWT Secret: {jwt_data['jwt_secret'][:20]}...")
    print(f"   ✅ Expires: {jwt_data['expires']}")
    print(f"   ✅ Scope: {', '.join(jwt_data['scope'])}")
    print(f"   ✅ Azure Secret: {jwt_data['azure_secret_name']}")

    # Save detailed configuration
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Save LICK configuration
    lick_config = {
        "metadata": {
            "generated": datetime.now(timezone.utc).isoformat(),
            "version": "LICK_v2.1",
            "azure_vault": generator.azure_vault_uri,
            "total_signatures": len(users),
        },
        "lick_signatures": [s for s in all_secrets if "lick_key" in s],
        "superadmin_jwt": [s for s in all_secrets if "jwt_token" in s][0],
    }

    config_file = f"korenet_lick_config_{timestamp}.json"
    with open(config_file, "w") as f:
        json.dump(lick_config, f, indent=2, default=str)

    print(f"\n📄 Configuration saved: {config_file}")

    # Generate Azure Key Vault storage script
    azure_script = generator.create_azure_key_vault_script(all_secrets)
    script_file = f"store_lick_keys_azure_{timestamp}.sh"

    with open(script_file, "w") as f:
        f.write(azure_script)

    # Make script executable (if on Unix-like system)
    try:
        os.chmod(script_file, 0o755)
    except:
        pass

    print(f"📜 Azure script saved: {script_file}")

    # Create environment variables file
    env_file = f"korenet_lick_env_{timestamp}.txt"
    with open(env_file, "w") as f:
        f.write("# KoreNet LICK Environment Variables\n")
        f.write(f"# Generated: {datetime.now(timezone.utc).isoformat()}\n\n")

        for secret in all_secrets:
            if "lick_key" in secret:
                user_env = secret["user_name"].upper().replace(" ", "_")
                f.write(f'export LICK_KEY_{user_env}="{secret["lick_key"]}"\n')
                f.write(
                    f'export LICK_SIGNATURE_{user_env}="{secret["lick_signature"]}"\n'
                )
            elif "jwt_token" in secret:
                f.write(f'export KORENET_SUPERADMIN_JWT="{secret["jwt_token"]}"\n')
                f.write(f'export KORENET_JWT_SECRET="{secret["jwt_secret"]}"\n')

        f.write(f"\n# Azure Key Vault\n")
        f.write(f'export AZURE_KEY_VAULT_NAME="{generator.azure_vault_name}"\n')
        f.write(f'export AZURE_KEY_VAULT_URI="{generator.azure_vault_uri}"\n')

    print(f"📝 Environment file saved: {env_file}")

    print("\n" + "=" * 70)
    print("🎉 LICK SIGNATURES AND SUPERADMIN JWT GENERATED SUCCESSFULLY!")
    print("=" * 70)

    print(f"\n📋 SUMMARY:")
    print(f"   • LICK Signatures Created: {len(users)}")
    print(f"   • Superadmin JWT Generated: 1")
    print(f"   • Azure Key Vault: {generator.azure_vault_name}")
    print(f"   • Configuration File: {config_file}")
    print(f"   • Azure Script: {script_file}")
    print(f"   • Environment File: {env_file}")

    print(f"\n🚀 NEXT STEPS:")
    print(f"   1. Run: chmod +x {script_file}")
    print(f"   2. Run: ./{script_file}")
    print(f"   3. Source: source {env_file}")
    print(f"   4. Update .env.production with new BENJII_SIGNATURE_KEY")

    print(f"\n🔑 SUPERADMIN JWT TOKEN:")
    print(f"   {jwt_data['jwt_token']}")

    return all_secrets


if __name__ == "__main__":
    try:
        all_secrets = main()
    except Exception as e:
        logger.error(f"❌ Error: {str(e)}")
        sys.exit(1)
