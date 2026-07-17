import base64
import re
import subprocess
import sys


def run(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return (out.stdout or "").strip()
    except Exception as e:  # noqa: BLE001
        return f"<err {e}>"


def sanitize(label, v):
    if not v or v.startswith("<err"):
        print(f"{label} = <empty/{v}>")
        return
    m = re.match(r"^(postgres(?:ql)?)://([^:@]+)(?::[^@]+)?@([^/:]+)(?::(\d+))?/([^?]+)", v)
    if m:
        print(f"{label} = URI OK  user={m.group(2)} host={m.group(3)} port={m.group(4)} db={m.group(5)} (pwd masked)")
        return
    if "Host=" in v or "Server=" in v:
        host = re.search(r"(?:Host|Server)=([^;]+)", v)
        db = re.search(r"Database=([^;]+)", v)
        usr = re.search(r"(?:Username|User Id|Uid)=([^;]+)", v, re.I)
        print(f"{label} = ADO.NET (NOT a URI)  host={host and host.group(1)} db={db and db.group(1)} user={usr and usr.group(1)}")
        return
    print(f"{label} = unknown fmt len={len(v)} prefix={v[:18]!r}")


def kv(name):
    return run(["az", "keyvault", "secret", "show", "--vault-name", "koreconfigsa", "--name", name, "--query", "value", "-o", "tsv"])


def k8s_secret_key(ns, secret, key):
    b64 = run(["kubectl", "get", "secret", secret, "-n", ns, "-o", f"jsonpath={{.data.{key}}}"])
    if not b64 or b64.startswith("<err"):
        return b64
    try:
        return base64.b64decode(b64).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return f"<decode err {e}>"


sanitize("KV KORENET-POSTGRES-URL", kv("KORENET-POSTGRES-URL"))
sanitize("KV pg-connection-string", kv("pg-connection-string"))
sanitize("KV database-url", kv("database-url"))
sanitize("k8s korenet-secrets/DATABASE_CONNECTION_STRING", k8s_secret_key("korenet", "korenet-secrets", "DATABASE_CONNECTION_STRING"))
sanitize("k8s korenet-secrets/DB_CONNECTION_STRING", k8s_secret_key("korenet", "korenet-secrets", "DB_CONNECTION_STRING"))
sanitize("k8s korenet-secrets/AZURE_POSTGRESQL_CONNECTION_STRING", k8s_secret_key("korenet", "korenet-secrets", "AZURE_POSTGRESQL_CONNECTION_STRING"))
sys.stdout.flush()
