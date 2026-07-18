import datetime as dt
import json
import os
import sys
from datetime import datetime, timezone


def ensure_azure_deps():
    try:
        import azure.identity  # noqa
        import azure.keyvault  # noqa
    except Exception:
        raise RuntimeError(
            "Azure SDK for Python is required in this environment to fetch Key Vault secrets."
        )


def fetch_kv_secret(vault_url: str, secret_name: str) -> str:
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient

    cred = DefaultAzureCredential()
    client = SecretClient(vault_url=vault_url, credential=cred)
    sec = client.get_secret(secret_name)
    if not sec.value:
        raise RuntimeError(f"Key Vault secret '{secret_name}' is empty or None")
    return sec.value


def write_env_export(key: str, value: str):
    path = f"/tmp/{key.lower()}.export"
    with open(path, "w") as f:
        f.write(f'export {key}="{value}"\n')
    return path


def generate_superadmin_token(hours: int = 24) -> str:
    import subprocess

    py = sys.executable or "python3"
    cmd = [py, "generate_superadmin_jwt_token.py", str(hours)]
    res = subprocess.run(
        cmd,
        cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Token generation failed: {res.stderr or res.stdout}")
    token = res.stdout.strip()
    if token.startswith("{") and "token" in token:
        parsed = json.loads(token)
        token = parsed["token"]
    return token


def main():
    ensure_azure_deps()
    vault = os.environ.get(
        "KORENET_KV_URL",
        "https://koreconfigsa.vault.azure.net",
    )
    secret_name = os.environ.get("KORENET_JWT_SECRET_NAME", "jwt-secret")
    secret = fetch_kv_secret(vault, secret_name)
    os.environ["KORENET_JWT_SECRET"] = secret
    token = generate_superadmin_token(int(os.environ.get("KORENET_TOKEN_HOURS", "24")))
    export_path = write_env_export("KORENET_PROD_TOKEN", token)
    print(
        json.dumps(
            {
                "ok": True,
                "export_file": export_path,
                "issued_at": dt.datetime.now(timezone.utc).isoformat() + "Z",
                "aud": "api.korenet.cloud",
                "iss": "korenet.cloud",
            }
        )
    )


if __name__ == "__main__":
    main()
