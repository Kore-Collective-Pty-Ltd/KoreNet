import subprocess, json

src_ns = "default"
secret_name = "wildcard-korenet-cloud-tls"
target_ns = ["korenet-umbrella", "koreid-deals", "satellite-network", "universal-core", "validators"]

# Get secret from default namespace
result = subprocess.run(
    ["kubectl", "get", "secret", secret_name, "-n", src_ns, "-o", "json"],
    capture_output=True, text=True
)
if result.returncode != 0:
    print(f"Failed to get secret: {result.stderr}")
    exit(1)

secret = json.loads(result.stdout)

# Strip immutable fields
for field in ["resourceVersion", "uid", "creationTimestamp"]:
    secret["metadata"].pop(field, None)
secret["metadata"].pop("annotations", None)  # remove last-applied annotation too

for ns in target_ns:
    secret["metadata"]["namespace"] = ns
    payload = json.dumps(secret)
    r = subprocess.run(
        ["kubectl", "apply", "-n", ns, "-f", "-"],
        input=payload, capture_output=True, text=True
    )
    status = "OK" if r.returncode == 0 else "FAIL"
    output = r.stdout.strip() or r.stderr.strip()
    print(f"[{status}] {ns}: {output}")
