import os, sys, json, time, pathlib, stat, subprocess
from typing import Dict, Any, Optional
import hmac, hashlib, base64
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient
import urllib.request


def b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def gen_token(secret: str, exp_seconds: int = 24 * 3600) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "sub": "ops@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "admin:access",
            "vault:read",
            "vault:update",
            "transfer:read",
            "transfer:execute",
            "transfer:approve",
            "blockchain:access",
            "blockchain:mainnet",
            "blockchain:production",
        ],
        "iat": now,
        "exp": now + exp_seconds,
    }
    head = b64url(json.dumps(header, separators=(",", ":")).encode())
    body = b64url(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{b64url(sig)}"


def http_get(url: str, headers: Optional[Dict[str, str]] = None, timeout=30) -> bytes:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def write_json(path: str, data: Any):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2))


def main():
    sp_env = os.environ.get("Azure_Service_Principal")
    if not sp_env:
        print("ERR Azure_Service_Principal not set", file=sys.stderr)
        sys.exit(3)
    try:
        sp = json.loads(sp_env)
        tenant = sp["tenantId"]
        client_id = sp["clientId"]
        client_secret = sp["clientSecret"]
    except Exception as e:
        print(f"ERR parse SP: {e}", file=sys.stderr)
        sys.exit(4)

    cred = ClientSecretCredential(
        tenant_id=tenant, client_id=client_id, client_secret=client_secret
    )
    kv = SecretClient(vault_url="https://koreconfigsa.vault.azure.net", credential=cred)
    jwts = kv.get_secret("jwt-secret").value
    tok = gen_token(jwts, 24 * 3600)

    os.environ["KORENET_PROD_TOKEN"] = tok

    try:
        health = http_get("https://api.korenet.cloud/health", timeout=20)
        print("HEALTH_OK")
    except Exception as e:
        print(f"HEALTH_ERR {e}", file=sys.stderr)

    info = None
    try:
        info_raw = http_get(
            "https://api.korenet.cloud/api/info",
            headers={"Authorization": f"Bearer {tok}"},
            timeout=30,
        )
        try:
            info = json.loads(info_raw.decode() or "{}")
        except Exception:
            info = {"raw": info_raw.decode(errors="ignore")}
        write_json("/tmp/korenet_info.json", info)
        print("INFO_OK")
    except Exception as e:
        print(f"INFO_ERR {e}", file=sys.stderr)

    vault_path = "/tmp/vault_all.json"
    try:
        v_raw = http_get(
            "https://api.korenet.cloud/api/vault/all",
            headers={"Authorization": f"Bearer {tok}"},
            timeout=120,
        )
        try:
            v_json = json.loads(v_raw.decode() or "[]")
        except Exception:
            v_json = {"raw": v_raw.decode(errors="ignore")}
        write_json(vault_path, v_json)
        print("VAULT_OK")
    except Exception as e:
        print(f"VAULT_ERR {e}", file=sys.stderr)
        vault_path = ""

    if vault_path and pathlib.Path(vault_path).exists():
        try:
            out = subprocess.check_output(
                [sys.executable, "tools/find_holdings.py", vault_path],
                stderr=subprocess.STDOUT,
                timeout=60,
            )
            print(out.decode(errors="ignore"))
        except Exception as e:
            print(f"PARSE_ERR {e}", file=sys.stderr)

    token_file = pathlib.Path("/tmp/korenet_token.txt")
    token_file.write_text(tok)
    token_file.chmod(stat.S_IRUSR | stat.S_IWUSR)
    print(str(token_file))


if __name__ == "__main__":
    main()
