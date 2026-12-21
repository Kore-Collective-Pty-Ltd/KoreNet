import base64
import subprocess


def kget(ns, key):
    r = subprocess.run(["kubectl", "get", "secret", "korenet-secrets", "-n", ns,
                        "-o", f"jsonpath={{.data.{key}}}"], capture_output=True, text=True, timeout=60)
    return r.stdout.strip()


def decode(b64):
    if not b64:
        return None
    try:
        return base64.b64decode(b64).decode("utf-8", "replace")
    except Exception:
        return None


def is_valid(plain, markers):
    return plain is not None and any(m in plain for m in markers)


# key -> markers that indicate a valid (not double-encoded) value
checks = {
    "storage-connection-string": ["AccountName=", "AccountKey=", "EndpointSuffix", "://"],
    "servicebus-connection-string": ["Endpoint=sb://", ".servicebus.windows.net", "SharedAccessKey"],
    "Cosmos__ConnectionString": ["AccountEndpoint=https"],
}

for key, markers in checks.items():
    s_b64 = kget("sentinel", key)
    k_b64 = kget("korenet", key)
    s_plain = decode(s_b64)
    k_plain = decode(k_b64)
    s_ok = is_valid(s_plain, markers)
    k_ok = is_valid(k_plain, markers)
    slen = len(s_plain) if s_plain else 0
    klen = len(k_plain) if k_plain else 0
    print(f"{key}: sentinel_ok={s_ok}(len{slen}) korenet_ok={k_ok}(len{klen})")
    if not s_ok and k_ok:
        # patch sentinel with korenet's base64 value
        patch = f'[{{"op":"replace","path":"/data/{key}","value":"{k_b64}"}}]'
        r = subprocess.run(["kubectl", "patch", "secret", "korenet-secrets", "-n", "sentinel",
                            "--type=json", "-p", patch], capture_output=True, text=True, timeout=60)
        print(f"  -> PATCHED sentinel/{key}: {r.stdout.strip()} {r.stderr.strip()}")
    elif s_ok:
        print(f"  -> sentinel/{key} already valid, no change")
    else:
        print(f"  -> CANNOT FIX {key} (korenet source not valid either)")
