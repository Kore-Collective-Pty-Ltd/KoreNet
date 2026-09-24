import base64
import json
import re
import subprocess
import sys
import urllib.parse


def kubectl(args, stdin=None):
    return subprocess.run(["kubectl", *args], input=stdin, capture_output=True, text=True, timeout=90)


# 1. Read the working ADO.NET DSN already used by the API
b64 = kubectl(["get", "secret", "korenet-secrets", "-n", "korenet",
               "-o", "jsonpath={.data.DATABASE_CONNECTION_STRING}"]).stdout.strip()
ado = base64.b64decode(b64).decode("utf-8")


def field(name):
    m = re.search(rf"{name}=([^;]+)", ado, re.I)
    return m.group(1).strip() if m else None


host = field("Host") or field("Server")
port = field("Port") or "5432"
db = field("Database")
user = field("Username") or field("User Id") or field("Uid")
pwd = field("Password")

if not all([host, db, user, pwd]):
    print(f"FATAL missing component host={host} db={db} user={user} pwd={'set' if pwd else 'MISSING'}")
    sys.exit(1)

uri = (f"postgresql://{urllib.parse.quote(user, safe='')}:"
       f"{urllib.parse.quote(pwd, safe='')}@{host}:{port}/{db}?sslmode=require")

# 2. Build Secret manifest for korenet-copilot namespace
manifest = {
    "apiVersion": "v1",
    "kind": "Secret",
    "metadata": {
        "name": "mcp-postgres-db",
        "namespace": "korenet-copilot",
        "labels": {"app.kubernetes.io/part-of": "korenet-mcp"},
    },
    "type": "Opaque",
    "data": {
        "POSTGRES_CONNECTION_STRING": base64.b64encode(uri.encode()).decode(),
    },
}

res = kubectl(["apply", "-f", "-"], stdin=json.dumps(manifest))
print("apply rc:", res.returncode)
print(res.stdout.strip())
if res.stderr.strip():
    print("STDERR:", res.stderr.strip())
# Sanitized confirmation only — no password printed
print(f"SECRET mcp-postgres-db -> POSTGRES_CONNECTION_STRING = postgresql://{user}:***@{host}:{port}/{db}?sslmode=require")
