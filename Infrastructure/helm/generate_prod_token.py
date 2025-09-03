<<<<<<< HEAD
import os, json, time, base64, hmac, hashlib, sys

def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()

def main():
    secret = os.environ.get("JWT_SECRET_KEY", "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade")
    issuer = os.environ.get("JWT_ISSUER", "korenet.cloud")
    audience = os.environ.get("JWT_AUDIENCE", "api.korenet.cloud")
    subject = os.environ.get("JWT_SUBJECT", "bryan@korenet.cloud")
    name = os.environ.get("JWT_NAME", subject)
    email = os.environ.get("JWT_EMAIL", subject)
    role = os.environ.get("JWT_ROLE", "superadmin")
    exp_seconds = int(os.environ.get("JWT_EXP_SECONDS", str(24*3600)))

    header = {"alg":"HS256","typ":"JWT"}
    now = int(time.time())
    payload = {
        "iss": issuer,
        "aud": audience,
        "sub": subject,
        "name": name,
        "username": subject,
        "email": email,
        "role": role,
        "permissions": [
            "vault:create","vault:read","vault:update","vault:delete",
            "transfer:execute","transfer:read","transfer:approve",
            "blockchain:access","blockchain:mainnet","blockchain:production"
        ],
        "iat": now,
        "exp": now + exp_seconds
    }

    segments = [b64url(json.dumps(header,separators=(',',':')).encode()),
                b64url(json.dumps(payload,separators=(',',':')).encode())]
    signing_input = ".".join(segments).encode()
    sig = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    token = ".".join(segments + [b64url(sig)])
    print(token)

if __name__ == "__main__":
    main()
||||||| merged common ancestors
=======
import os, json, time, base64, hmac, hashlib, sys

def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()

def main():
    secret = os.environ.get("KORENET_JWT_SECRET", os.environ.get("JWT_SECRET_KEY", ""))
    issuer = os.environ.get("JWT_ISSUER", "korenet.cloud")
    audience = os.environ.get("JWT_AUDIENCE", "api.korenet.cloud")
    subject = os.environ.get("JWT_SUBJECT", "bryan@korenet.cloud")
    name = os.environ.get("JWT_NAME", subject)
    email = os.environ.get("JWT_EMAIL", subject)
    role = os.environ.get("JWT_ROLE", "superadmin")
    exp_seconds = int(os.environ.get("JWT_EXP_SECONDS", str(24*3600)))

    header = {"alg":"HS256","typ":"JWT"}
    now = int(time.time())
    payload = {
        "iss": issuer,
        "aud": audience,
        "sub": subject,
        "name": name,
        "username": subject,
        "email": email,
        "role": role,
        "permissions": [
            "vault:create","vault:read","vault:update","vault:delete",
            "transfer:execute","transfer:read","transfer:approve",
            "blockchain:access","blockchain:mainnet","blockchain:production"
        ],
        "iat": now,
        "exp": now + exp_seconds
    }

    segments = [b64url(json.dumps(header,separators=(',',':')).encode()),
                b64url(json.dumps(payload,separators=(',',':')).encode())]
    signing_input = ".".join(segments).encode()
    sig = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    token = ".".join(segments + [b64url(sig)])
    print(token)

if __name__ == "__main__":
    main()
>>>>>>> origin/main
