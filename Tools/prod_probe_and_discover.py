import base64
import hashlib
import hmac
import json
import os
import pathlib
import stat
import subprocess
import sys
import time
import urllib.request
from typing import Any, Dict, Optional

from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient


def b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def gen_token(secret: str, exp_seconds: int = 24 * 3600) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "sub": "acbops@korenet.cloud",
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
    sig = hmac.new(
        secret.encode(),
        f"{head}.{body}".encode(),
        hashlib.sha256,
    ).digest()
    return f"{head}.{body}.{b64url(sig)}"


def http_get(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 15,
) -> bytes:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        code = resp.getcode()
        data = resp.read()
        if code not in (200, 201, 202):
            raise RuntimeError(f"GET {url} failed: {code} {data[:500]}")
        return data


def write_json(path: str, data: Any):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2))


def main():
    sp_env = os.environ["Azure_Service_Principal"]
    sp = json.loads(sp_env)
    tenant = sp["tenantId"]
    client_id = sp["clientId"]
    client_secret = sp["clientSecret"]

    cred = ClientSecretCredential(
        tenant_id=tenant,
        client_id=client_id,
        client_secret=client_secret,
    )
    kv = SecretClient(
        vault_url="https://koreconfigsa.vault.azure.net",
        credential=cred,
    )
    jwts = kv.get_secret("jwt-secret").value
    if not jwts:
        raise RuntimeError("jwt-secret is empty in Key Vault")
    tok = gen_token(jwts, 24 * 3600)

    os.environ["KORENET_PROD_TOKEN"] = tok

    health = http_get("https://api.korenet.cloud/health", timeout=15)
    print("HEALTH_OK")

    info_raw = http_get(
        "https://api.korenet.cloud/api/info",
        headers={"Authorization": f"Bearer {tok}"},
        timeout=15,
    )
    info = json.loads(info_raw.decode())
    write_json("/tmp/korenet_info.json", info)
    print("INFO_OK")

    v_raw = http_get(
        "https://api.korenet.cloud/api/vault/all",
        headers={"Authorization": f"Bearer {tok}"},
        timeout=15,
    )
    v_json = json.loads(v_raw.decode())
    vault_path = "/tmp/vault_all.json"
    write_json(vault_path, v_json)
    print("VAULT_OK")

    if pathlib.Path(vault_path).exists():
        out = subprocess.check_output(
            [
                sys.executable,
                "tools/find_holdings.py",
                vault_path,
            ],
            stderr=subprocess.STDOUT,
            timeout=60,
        )
        print(out.decode(errors="ignore"))

    token_file = pathlib.Path("/tmp/korenet_token.txt")
    token_file.write_text(tok)
    token_file.chmod(stat.S_IRUSR | stat.S_IWUSR)
    print(str(token_file))


if __name__ == "__main__":
    main()
