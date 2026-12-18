#!/usr/bin/env python3
import jwt
import datetime
import os


def generate_fresh_jwt():
    """Generate fresh JWT token using available JWT_SECRET"""

    jwt_secret = os.getenv("JWT_SECRET")
    if not jwt_secret:
        print("❌ JWT_SECRET not found in environment")
        return None

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(hours=24),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write,korevault.read,pdf.view",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": "superadmin",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress": "bryan@korenet.cloud",
    }

    token = jwt.encode(payload, jwt_secret, algorithm="HS256")
    print(f"✅ Generated fresh JWT token")
    return token


if __name__ == "__main__":
    token = generate_fresh_jwt()
    if token:
        print(f"Token: {token}")
        print(f"\nExport command:")
        print(f"export KORENET_PROD_TOKEN='{token}'")
