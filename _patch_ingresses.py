"""
Bulk-patch all ingresses with bad/private-CA TLS secrets to use wildcardcloudcert-fullchain (GoDaddy).
Reads _ingress_audit.txt (pipe-separated: ns|name|host|secret).
Skips ingresses that already have valid LE certs.
"""
import subprocess, json, os, tempfile

# These already have valid Let's Encrypt certs — do NOT touch
SKIP = {
    ("default", "superadmin-dashboard"),
    ("default", "korenet-superadmin-dashboard"),
    ("default", "korenet-superadmin-dashboard-grpc"),
    ("default", "swift-gateway"),
}

# Only repatch ingresses currently using one of these bad secrets
BAD_SECRETS = {
    "korenet-api-wildcard-tls",   # private CA
    "wildcaldcloudcert",           # wrong domain
    "wildcardcloudcert",           # not a wildcard
    "korenetcloud",                # single-domain cert (only valid in default ns)
}

patched = 0
skipped = 0
failed = 0

with open("_ingress_audit.txt", encoding="utf-8") as f:
    lines = [l.strip() for l in f if l.strip()]

for line in lines:
    parts = line.split("|")
    if len(parts) != 4:
        print(f"SKIP malformed: {line}")
        continue
    ns, name, host, secret = parts

    if (ns, name) in SKIP:
        skipped += 1
        continue

    if secret not in BAD_SECRETS:
        skipped += 1
        continue

    patch = json.dumps({
        "spec": {
            "tls": [{"hosts": [host], "secretName": "wildcardcloudcert-fullchain"}]
        }
    })

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as pf:
        pf.write(patch)
        pf_name = pf.name

    try:
        result = subprocess.run(
            ["kubectl", "patch", "ingress", name, "-n", ns,
             "--type=merge", f"--patch-file={pf_name}"],
            capture_output=True, text=True, timeout=15
        )
    finally:
        os.unlink(pf_name)

    if result.returncode == 0:
        patched += 1
        if patched % 50 == 0:
            print(f"  ... {patched} patched so far")
    else:
        failed += 1
        print(f"FAIL {ns}/{name}: {result.stderr.strip()}")

print(f"\nDone: {patched} patched, {skipped} skipped, {failed} failed")
