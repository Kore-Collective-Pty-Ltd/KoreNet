import os, json, time, base64, hmac, hashlib, sys


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def sign_hs256(header: dict, payload: dict, key: bytes) -> str:
    header_b64 = b64url(
        json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    payload_b64 = b64url(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(key, signing_input, hashlib.sha256).digest()
    sig_b64 = b64url(sig)
    return f"{header_b64}.{payload_b64}.{sig_b64}"


def derive_key(raw_secret: str) -> bytes:
    try:
        d1 = base64.b64decode(raw_secret, validate=True)
        try:
            inner = base64.b64decode(d1.decode("utf-8"), validate=True)
            key = inner
        except Exception:
            key = d1
    except Exception:
        key = raw_secret.encode("utf-8")
    if len(key) not in (16, 24, 32):
        key = hashlib.sha256(key).digest()
    return key


def build_payload(email: str, exp_seconds: int, tracking: str):
    now = int(time.time())
    return {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "sub": email,
        "name": email,
        "username": email,
        "email": email,
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,blockchain:production,vault_admin:access",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
        "wise_integration": True,
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": email,
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": email,
        "iat": now,
        "nbf": now,
        "exp": now + exp_seconds,
        "trace": tracking,
    }


def main():
    tracking = os.getenv("TRACKING_ID", "D1872087387637")
    email = os.getenv("KORENET_SUPERADMIN_EMAIL", "bryan@korenet.cloud")
    exp_seconds = int(os.getenv("JWT_EXP_SECONDS", str(24 * 3600)))
    raw_secret = (
        os.getenv("KORENET_JWT_SECRET")
        or os.getenv("JWT_SECRET")
        or os.getenv("JWT_SECRET_KEY")
        or "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
    )
    key = derive_key(raw_secret)
    header = {"alg": "HS256", "typ": "JWT"}

    korenet_payload = build_payload(email, exp_seconds, tracking)
    korenet_token = sign_hs256(header, korenet_payload, key)

    sentinel_secret = os.getenv("SENTINEL_JWT_SECRET") or raw_secret
    sentinel_key = derive_key(sentinel_secret)
    sentinel_payload = build_payload(email, exp_seconds, tracking)
    sentinel_token = sign_hs256(header, sentinel_payload, sentinel_key)

    output = {
        "tracking": tracking,
        "korenet_superadmin_token": korenet_token,
        "sentinel_ops_token": sentinel_token,
        "claims_preview": {
            "iss": korenet_payload["iss"],
            "aud": korenet_payload["aud"],
            "sub": korenet_payload["sub"],
            "role": korenet_payload["role"],
            "roles": korenet_payload["roles"],
            "permissions": korenet_payload["permissions"],
            "iat": korenet_payload["iat"],
            "exp": korenet_payload["exp"],
            "trace": korenet_payload["trace"],
        },
    }
    print(json.dumps(output))


if __name__ == "__main__":
    main()
