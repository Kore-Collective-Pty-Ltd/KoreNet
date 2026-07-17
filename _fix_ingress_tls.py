import subprocess, json, os, tempfile

kubectl = os.path.join(os.environ["USERPROFILE"], ".kube", "kubectl.exe")

ingresses = [
    ("aile-dashboard",                    "aile.korenet.cloud"),
    ("dex-dashboard",                     "dex.korenet.cloud"),
    ("ecostress-lab",                     "ecostress.korenet.cloud"),
    ("lick-dashboard",                    "lick.korenet.cloud"),
    ("overdraft-dashboard",               "overdraft.korenet.cloud"),
    ("superadmin-dashboard",              "superadmin.korenet.cloud"),
    ("treasury-dashboard",                "treasury.korenet.cloud"),
    ("swift-gateway",                     "swift.korenet.cloud"),
    ("korenet-superadmin-dashboard",      "superadmin.korenet.cloud"),
    ("korenet-superadmin-dashboard-grpc", "superadmin-grpc.korenet.cloud"),
]

for name, fqdn in ingresses:
    patch = {
        "spec": {
            "ingressClassName": "nginx",
            "tls": [{"hosts": [fqdn], "secretName": "wildcard-korenet-cloud-tls"}]
        },
        "metadata": {
            "annotations": {
                "nginx.ingress.kubernetes.io/ssl-redirect": "true",
                "nginx.ingress.kubernetes.io/force-ssl-redirect": "true",
                "nginx.ingress.kubernetes.io/proxy-body-size": "50m",
                "nginx.ingress.kubernetes.io/enable-http2": "true",
                "cert-manager.io/cluster-issuer": "letsencrypt-prod"
            }
        }
    }
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump(patch, f)
        tmp = f.name
    r = subprocess.run(
        [kubectl, "patch", "ingress", name, "-n", "default", "--type=merge", "--patch-file", tmp],
        capture_output=True, text=True
    )
    os.unlink(tmp)
    out = (r.stdout + r.stderr).strip().splitlines()
    print(f"  {name}: {out[-1] if out else 'no output'}")

print("\nDone.")
