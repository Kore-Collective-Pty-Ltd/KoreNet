#!/usr/bin/env python3
"""Probe SAMOS rail surfaces for account visibility (read-only)."""
import base64, hashlib, hmac, json, os, subprocess, time
import urllib.request, urllib.error

def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
AZ = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

def kv(name):
    p = subprocess.run([AZ, "keyvault", "secret", "show", "--vault-name",
                        "koreconfigsa", "--name", name, "--query", "value",
                        "-o", "tsv"], capture_output=True, text=True, shell=False)
    return p.stdout.strip() if p.returncode == 0 else ""

jwt_secret = kv("SARB-JWT-SECRET")
now = int(time.time())
seg = b64(json.dumps({"alg":"HS256","typ":"JWT","kid":"korenet-rails-hs256-g1"}).encode()) + "." + \
      b64(json.dumps({"iss":"https://auth.korenet.cloud",
                      "aud":["https://api.korenet.cloud","https://sarb.korenet.cloud"],
                      "sub":"tenant:sarb","iat":now,"nbf":now-60,"exp":now+3600,
                      "jti":b64(os.urandom(16)),
                      "scope":"rails:read transfers:read vault:read ledger:read compliance:read nostro:read regulator:read"}).encode())
tok = seg + "." + b64(hmac.new(jwt_secret.encode(), seg.encode(), hashlib.sha256).digest())

def get(url):
    req = urllib.request.Request(url)
    req.add_header("Authorization", f"Bearer {tok}")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read(8000).decode("utf-8","replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(2000).decode("utf-8","replace")
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"

paths = [
    "/api/KorePayX/payment-rails",
    "/api/v1/rails",
    "/api/v1/samos/accounts",
    "/api/v1/samos/status",
    "/api/v1/rail/samos",
    "/api/Samos/accounts",
    "/api/RailDispatcher/connectors",
    "/api/v1/connectors",
    "/api/open-banking/account-information/accounts",
]
for base in ["https://api.korenet.cloud", "https://sarb.korenet.cloud"]:
    print(f"### {base}")
    for p in paths:
        st, body = get(base + p)
        print(f"  GET {p} -> {st}")
        if st and st < 300:
            print("    " + body[:800].replace("\n"," "))
