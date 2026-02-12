import os, sys, base64, hashlib, json, time, hmac


def try_b64(s: str) -> bytes | None:
    try:
        return base64.b64decode(s, validate=True)
    except Exception:
        return None


def derive_key_from_config(raw_secret: str) -> bytes:
    key_bytes = None
    first = try_b64(raw_secret)
    if first is not None:
        try:
            inner_str = first.decode("utf-8")
        except Exception:
            inner_str = None
        if inner_str is not None:
            second = try_b64(inner_str)
            if second is not None:
                key_bytes = second
    if key_bytes is None:
        single = try_b64(raw_secret)
        if single is not None:
            key_bytes = single
    if key_bytes is None:
        key_bytes = raw_secret.encode("utf-8")
    if len(key_bytes) not in (16, 24, 32):
        key_bytes = hashlib.sha256(key_bytes).digest()
    return key_bytes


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


def main():
    if len(sys.argv) < 2:
        print("usage: gen_korenet_token.py <raw_secret> [email]", file=sys.stderr)
        sys.exit(1)
    raw_secret = sys.argv[1]
    email = sys.argv[2] if len(sys.argv) > 2 else "bryan@korenet.cloud"
    key = derive_key_from_config(raw_secret)
    now = int(time.time())
    exp = now + 60 * 60
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "nbf": now,
        "exp": exp,
        "sub": email,
        "name": email,
        "email": email,
        "role": "superadmin",
        "roles": [
            "transfers.write",
            "transfers.read",
            "pdf.view",
            "korevault.read",
            "korevault.write",
        ],
        "permissions": [
            "transfer:execute",
            "transfer:approve",
            "vault:read",
            "vault:update",
            "blockchain:mainnet",
        ],
    }
    token = sign_hs256(header, payload, key)
    print(token)


if __name__ == "__main__":
    main()
