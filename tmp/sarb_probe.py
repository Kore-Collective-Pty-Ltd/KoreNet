#!/usr/bin/env python3
"""Read-only SARB/KoreNet open-banking probe.

Mints the SARB tenant JWT (HS256, per welcome-packs/sarb client_config.yaml)
from koreconfigsa, then GETs read-only endpoints on api.korenet.cloud and
sarb.korenet.cloud looking for Kore Collective accounts. Also tries the
NOSTRO-API-TOKEN as a bearer. Prints status codes + truncated bodies only.
"""
import base64, hashlib, hmac, json, os, ssl, subprocess, sys, time
import urllib.request, urllib.error

def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

AZ = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

def kv(name):
    p = subprocess.run([AZ, "keyvault", "secret", "show", "--vault-name",
                        "koreconfigsa", "--name", name, "--query", "value",
                        "-o", "tsv"], capture_output=True, text=True, shell=False)
    return p.stdout.strip() if p.returncode == 0 else ""

jwt_secret = kv("SARB-JWT-SECRET")
api_key = kv("SARB-API-KEY")
nostro_tok = kv("NOSTRO-API-TOKEN")

now = int(time.time())
header = {"alg": "HS256", "typ": "JWT", "kid": "korenet-rails-hs256-g1"}
claims = {
    "iss": "https://auth.korenet.cloud",
    "aud": ["https://api.korenet.cloud", "https://sarb.korenet.cloud"],
    "sub": "tenant:sarb",
    "iat": now, "nbf": now - 60, "exp": now + 3600,
    "jti": b64(os.urandom(16)),
    "scope": "rails:read transfers:read vault:read ledger:read compliance:read nostro:read regulator:read",
}
seg = b64(json.dumps(header).encode()) + "." + b64(json.dumps(claims).encode())
sig = b64(hmac.new(jwt_secret.encode(), seg.encode(), hashlib.sha256).digest())
sarb_jwt = seg + "." + sig

CERT_DIR = os.path.join(os.path.dirname(__file__), "..", "welcome-packs", "sarb", "certificates")
CLIENT_PEM = os.path.abspath(os.path.join(CERT_DIR, "sarb-client.pem"))
CA = os.path.abspath(os.path.join(CERT_DIR, "korenet-issuing-ca.crt"))

ctx = ssl.create_default_context(cafile=CA if os.path.exists(CA) else None)
if os.path.exists(CLIENT_PEM):
    ctx.load_cert_chain(CLIENT_PEM)

def get(url, bearer=None, extra=None, mtls=True):
    req = urllib.request.Request(url)
    if bearer:
        req.add_header("Authorization", f"Bearer {bearer}")
    if api_key:
        req.add_header("X-API-Key", api_key)
    for k, v in (extra or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=20, context=ctx if mtls else None) as r:
            body = r.read(4000).decode("utf-8", "replace")
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, e.read(2000).decode("utf-8", "replace")
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"

BASES = ["https://api.korenet.cloud", "https://sarb.korenet.cloud"]
PATHS = [
    "/api/open-banking/health",
    "/api/open-banking/banks",
    "/api/open-banking/nostro/accounts",
    "/api/v1/health",
    "/api/v1/directory/accounts",
    "/api/v1/accounts",
]

print("== SARB tenant JWT minted (HS256, sub tenant:sarb) ==")
print(f"client cert present: {os.path.exists(CLIENT_PEM)} | ca present: {os.path.exists(CA)}")
print(f"secrets: jwt_secret={'SET' if jwt_secret else 'UNSET'} api_key={'SET' if api_key else 'UNSET'} nostro_token={'SET' if nostro_tok else 'UNSET'}")

for base in BASES:
    print(f"\n### {base} — SARB JWT (mTLS) ###")
    for p in PATHS:
        st, body = get(base + p, bearer=sarb_jwt)
        print(f"  GET {p} -> {st}")
        if st and st < 300:
            print("    " + body[:600].replace("\n", " "))

print("\n### api.korenet.cloud — NOSTRO-API-TOKEN as bearer ###")
for p in ["/api/open-banking/nostro/accounts", "/api/open-banking/banks", "/api/v1/accounts"]:
    st, body = get("https://api.korenet.cloud" + p, bearer=nostro_tok)
    print(f"  GET {p} -> {st}")
    if st and st < 300:
        print("    " + body[:600].replace("\n", " "))

print("\n### api.korenet.cloud — API key only, no bearer ###")
for p in ["/api/open-banking/nostro/accounts", "/api/open-banking/banks"]:
    st, body = get("https://api.korenet.cloud" + p, bearer=None)
    print(f"  GET {p} -> {st}")
    if st and st < 300:
        print("    " + body[:600].replace("\n", " "))
