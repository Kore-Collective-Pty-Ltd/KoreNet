import os
import sys
import json
import datetime as dt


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
    return sec.value


def write_env_export(key: str, value: str):
    path = f"/tmp/{key.lower()}.export"
    with open(path, "w") as f:
        f.write(f'export {key}="{value}"\n')
    return path


def generate_superadmin_token(hours: int = 24) -> str:
    import subprocess, tempfile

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
        try:
            token = json.loads(token).get("token", token)
        except Exception:
            pass
    return token


def main():
    ensure_azure_deps()
    vault = os.environ.get("KORENET_KV_URL", "https://koreconfigsa.vault.azure.net")
    secret_name = os.environ.get("KORENET_JWT_SECRET_NAME", "jwt-secret")
    try:
        secret = fetch_kv_secret(vault, secret_name)
    except Exception as e:
        print(json.dumps({"ok": False, "step": "kv_fetch", "error": str(e)}))
        sys.exit(1)
    os.environ["KORENET_JWT_SECRET"] = secret
    try:
        token = generate_superadmin_token(
            int(os.environ.get("KORENET_TOKEN_HOURS", "24"))
        )
    except Exception as e:
        print(json.dumps({"ok": False, "step": "token_generate", "error": str(e)}))
        sys.exit(2)
    export_path = write_env_export("KORENET_PROD_TOKEN", token)
    print(
        json.dumps(
            {
                "ok": True,
                "export_file": export_path,
                "issued_at": dt.datetime.utcnow().isoformat() + "Z",
                "aud": "api.korenet.cloud",
                "iss": "korenet.cloud",
            }
        )
    )


if __name__ == "__main__":
    main()
