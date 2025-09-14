import os
import time
import hashlib
import jwt

def main():
    secret = os.getenv("KORENET_JWT_SECRET", "")
    if not secret:
        raise SystemExit("KORENET_JWT_SECRET not set")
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
