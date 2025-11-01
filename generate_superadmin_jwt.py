import os
import time
import hashlib
import json
from pathlib import Path
import jwt


def main():
    secret = os.getenv("KORENET_JWT_SECRET", "")
    if not secret:
        appsettings = Path("KoreNet.API/appsettings.json")
        if not appsettings.exists():
            raise SystemExit(
                "KORENET_JWT_SECRET not set and appsettings.json not found"
            )
        data = json.loads(appsettings.read_text())
        jwt_cfg = data.get("JWT", {})
        secret = jwt_cfg.get("SecretKey", "")
        if not secret:
            raise SystemExit(
                "KORENET_JWT_SECRET not set and JWT.SecretKey missing in appsettings.json"
            )
    key_bytes = hashlib.sha256(secret.encode("utf-8")).digest()
    now = int(time.time())
    payload = {
        "sub": "superadmin",
        "name": "KoreNet Superadmin",
        "email": os.getenv("KORENET_SUPERADMIN_EMAIL", "bryan@korechain.cloud"),
        "role": "superadmin",
        "permissions": ["*"],
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "iat": now,
        "exp": now + 72 * 3600,
        "iss": os.getenv("KORENET_JWT_ISSUER", "korenet.cloud"),
        "aud": os.getenv("KORENET_JWT_AUDIENCE", "api.korenet.cloud"),
    }
    token = jwt.encode(payload, key_bytes, algorithm="HS256")
    print(token)


if __name__ == "__main__":
    main()
