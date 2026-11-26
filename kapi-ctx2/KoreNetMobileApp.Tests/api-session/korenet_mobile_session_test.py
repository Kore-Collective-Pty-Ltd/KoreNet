#!/usr/bin/env python3
"""KoreNet mobile API session test — anonymous + authenticated contract probe.

Usage:
    python KoreNetMobileApp.Tests/api-session/korenet_mobile_session_test.py                 # anonymous probe
    python KoreNetMobileApp.Tests/api-session/korenet_mobile_session_test.py --username U --password P
    python KoreNetMobileApp.Tests/api-session/korenet_mobile_session_test.py --env-file KoreNetMobileApp.Tests/api-session/.korenet-test.env
    python KoreNetMobileApp.Tests/api-session/korenet_mobile_session_test.py --username U --kv-secret MY-SECRET-NAME
    KORENET_TEST_USER=U KORENET_TEST_PASSWORD=P python KoreNetMobileApp.Tests/api-session/korenet_mobile_session_test.py

Credentials may also live in a gitignored dotenv file (default
KoreNetMobileApp.Tests/api-session/.korenet-test.env) containing:
    KORENET_TEST_USER=<username>
    KORENET_TEST_PASSWORD=<password>
Or in the koreconfigsa Azure Key Vault (--kv-secret, --kv-vault to
override the vault name). Values are consumed by the script only —
fetched in-process via az and never printed to output.

What it does, in order:
  1. Health checks on api.korenet.cloud + id.korenet.cloud + sentinelapi
  2. If credentials supplied: POST {username,password} to the verified identity
     login, captures access_token/refresh_token, decodes JWT claims
  3. Exercises every protected route the mobile client calls, with and without
     the bearer token, and records status + payload sanity
  4. POSTs refresh?refresh_token= to verify renewal
  5. POSTs logout and re-checks the token is revoked
  6. Prints a classified matrix — nothing is marked "verified" unless a real
     authenticated response proved it.
"""
import argparse, base64, json, sys, urllib.request, urllib.parse, urllib.error

API = "https://api.korenet.cloud/api/v1"
ID = "https://id.korenet.cloud/api/v1"
SENTINEL = "https://sentinelapi.korenet.cloud"

ROUTES_GET = [
    "vaults", "settlements", "payments", "accounts", "organisations",
    "user/profile", "users/profile", "me", "beneficiaries", "approvals/pending",
    "ledgerentries", "ledger-entries", "confirmations", "reconciliation/exceptions",
    "documents", "documents/list", "chain/transactions", "chain/networks",
    "observability/health", "observability/metrics", "observability/events",
    "observability/traces", "observability/ledger-sync", "mobile/config",
    "devices/enroll/status", "notifications",
]
ROUTES_PARAM = [
    ("vaults/{id}", "vaults/vlt-probe"),
    ("payments/{id}", "payments/probe"),
    ("settlement/instructions/{id}", "settlement/instructions/probe"),
    ("settlements/{id}", "settlements/probe"),
    ("confirmations/payments/{id}", "confirmations/payments/probe"),
    ("escrow/{id}/status", "escrow/probe/status"),
    ("chain/transactions/{id}", "chain/transactions/probe"),
    ("chain/confirmations/{hash}?network=bitcoin", "chain/confirmations/probe?network=bitcoin"),
]

def call(url, method="GET", body=None, token=None, timeout=12):
    req = urllib.request.Request(url, method=method)
    req.add_header("Accept", "application/json")
    req.add_header("X-Correlation-ID", "mobile-session-test")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=timeout) as r:
            return r.status, r.read()[:4096]
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:4096]
    except Exception as e:
        return 0, str(e).encode()

def jwt_claims(token):
    try:
        part = token.split(".")[1]
        part += "=" * (-len(part) % 4)
        return json.loads(base64.urlsafe_b64decode(part))
    except Exception:
        return {}

def shape(body):
    try:
        j = json.loads(body)
        if isinstance(j, list):
            return f"array[{len(j)}]"
        if isinstance(j, dict):
            keys = [k for k, v in j.items() if isinstance(v, list)]
            return "{" + f"keys:{len(j)}, arrays:{keys[:3]}" + "}"
        return type(j).__name__
    except Exception:
        return f"raw[{len(body)}B]"

def load_dotenv(path):
    """Minimal dotenv reader — keys/values stay inside this process only."""
    values = {}
    try:
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            values[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return values

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--username", default=None)
    ap.add_argument("--password", default=None)
    ap.add_argument("--env-file", default="KoreNetMobileApp.Tests/api-session/.korenet-test.env")
    ap.add_argument("--kv-secret", default=None,
                    help="Key Vault secret NAME holding the test password (fetched via az, value stays in-process)")
    ap.add_argument("--kv-token-secret", default=None,
                    help="Key Vault secret NAME holding a bearer token or JSON token bundle")
    ap.add_argument("--kv-token-key", default=None,
                    help="Key inside a JSON token bundle (e.g. 'korenet'); default: first access_token/token-looking value")
    ap.add_argument("--kv-vault", default="koreconfigsa")
    import os, subprocess
    args = ap.parse_args()
    dotenv = load_dotenv(args.env_file)
    def cred(flag, key):
        return flag or os.environ.get(key) or dotenv.get(key)
    user = cred(args.username, "KORENET_TEST_USER")
    pwd = cred(args.password, "KORENET_TEST_PASSWORD")
    def kv_read(name):
        out = subprocess.run(
            ["az.cmd" if os.name == "nt" else "az", "keyvault", "secret", "show",
             "--vault-name", args.kv_vault, "--name", name,
             "--query", "value", "-o", "tsv"],
            capture_output=True, text=True, timeout=30)
        return out.stdout.strip() if out.returncode == 0 else None

    if not pwd and args.kv_secret:
        pwd = kv_read(args.kv_secret)
        if not pwd:
            print(f"[kv] could not read secret {args.kv_secret}")

    direct_token = None
    if args.kv_token_secret:
        raw = kv_read(args.kv_token_secret)
        if raw:
            try:
                bundle = json.loads(raw)
                if args.kv_token_key:
                    direct_token = bundle.get(args.kv_token_key)
                else:
                    for k, v in bundle.items():
                        if isinstance(v, str) and v.startswith("eyJ"):
                            direct_token = v
                            print(f"[kv-token] using key '{k}'")
                            break
            except json.JSONDecodeError:
                direct_token = raw if raw.startswith("eyJ") else None
        if not direct_token:
            print(f"[kv-token] no usable token in {args.kv_token_secret}")

    print("=" * 70)
    print("KoreNet mobile API session test — 2026-10-03")
    print("=" * 70)

    # 1. Health
    for host in ["https://api.korenet.cloud", "https://id.korenet.cloud", SENTINEL]:
        s, b = call(f"{host}/health")
        print(f"[health] {host}: {s} {b[:80].decode(errors='replace')}")

    # 2. Login (or direct service token)
    token = refresh = None
    if direct_token:
        token = direct_token
        claims = jwt_claims(token)
        print(f"\n[token] direct bearer — iss={claims.get('iss')} sub={claims.get('sub')} exp={claims.get('exp')}")
    elif user and pwd:
        s, b = call(f"{ID}/auth/login", "POST", {"username": user, "password": pwd})
        print(f"\n[login] {s} -> {shape(b)}")
        if s == 200:
            j = json.loads(b)
            token = j.get("access_token") or j.get("token")
            refresh = j.get("refresh_token") or j.get("refreshToken")
            print(f"[login] token: {'got' if token else 'MISSING'}, refresh: {'got' if refresh else 'none'}")
            claims = jwt_claims(token or "")
            if claims:
                print(f"[login] claims: sub={claims.get('sub')}, iss={claims.get('iss')}, "
                      f"aud={claims.get('aud')}, exp={claims.get('exp')}, roles={claims.get('role', claims.get('roles'))}")
        else:
            print(f"[login] FAILED: {b[:200].decode(errors='replace')}")
    elif user or pwd:
        print("\n[login] partial credentials — anonymous mode only")
    else:
        print("\n[login] no credentials — anonymous mode only")

    # 3. Route matrix
    print("\n" + "-" * 70)
    print(f"{'route':42} {'anon':5} {'auth':5} {'shape'}")
    print("-" * 70)
    for path in ROUTES_GET:
        s0, _ = call(f"{API}/{path}")
        s1, b1 = call(f"{API}/{path}", token=token) if token else (None, None)
        print(f"{path:42} {s0:<5} {str(s1 or '-'):5} {shape(b1) if b1 else ''}")
    for label, path in ROUTES_PARAM:
        s0, _ = call(f"{API}/{path}")
        s1, b1 = call(f"{API}/{path}", token=token) if token else (None, None)
        print(f"{label:42} {s0:<5} {str(s1 or '-'):5} {shape(b1) if b1 else ''}")

    # 4. Refresh
    if refresh:
        s, b = call(f"{ID}/auth/refresh?refresh_token={urllib.parse.quote(refresh)}", "POST", {})
        print(f"\n[refresh] {s} -> {shape(b)}")
        if s == 200:
            j = json.loads(b)
            new_tok = j.get("access_token") or j.get("token")
            if new_tok:
                token = new_tok
                print("[refresh] new access token issued")
    elif token:
        print("\n[refresh] skipped — no refresh_token in login response")

    # 5. Logout
    if token:
        s, b = call(f"{ID}/auth/logout", "POST", {}, token=token)
        print(f"[logout] {s} -> {b[:120].decode(errors='replace')}")
        s2, _ = call(f"{API}/vaults", token=token)
        print(f"[logout] post-logout token validity check -> /vaults {s2}")

    print("\nDone. Nothing above marked verified unless an authenticated 200 proved it.")

if __name__ == "__main__":
    main()
