#!/usr/bin/env python3
import jwt
import datetime
from datetime import timezone

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade"

now = datetime.datetime.now(timezone.utc)
payload = {
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "exp": now + datetime.timedelta(days=30),
    "iat": now,
    "nbf": now,
    "sub": "general-benjii",
    "name": "General Benjii",
    "email": "benjii@korenet.cloud",
    "role": "superadmin",
    "roles": "korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,admin.access,vault_admin.access,forced_credit.execute",
    "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:production,admin:access,vault_admin:access,forced_credit:execute,emergency:override",
    "vault_access": ["*"],
    "blockchain_mode": "PRODUCTION",
    "transfer_authority": "superadmin",
    "multi_signature_override": True,
    "force_credit_enabled": True,
    "emergency_override": True,
}

token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
print(token)
