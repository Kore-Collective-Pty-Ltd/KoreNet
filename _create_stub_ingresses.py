"""Create ingress entries for stub services that are missing them."""
import subprocess, tempfile, os

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"

SERVICES_NEEDING_INGRESS = [
    "btc-rpc",
    "explorer",
    "financialdataproviders",
    "ifich",
    "kesf",
    "korechain-rpc",
    "korenext",
    "korepaymentmirror",
    "koretradex",
    "messagingrail-adapters",
    "paylocksx",
    "paymentdiagnostics",
    "quantumhandshake",
    "satellitemesh",
    "togglemanagement",
    "ws-rpc",
]

def create_ingress_yaml(svc_name: str) -> str:
    host = f"{svc_name}.korenet.cloud"
    ingress_name = f"korenet-{svc_name}"
    return f"""apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {ingress_name}
  namespace: default
  annotations:
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
    cert-manager.io/cluster-issuer: letsencrypt-prod
spec:
  ingressClassName: nginx
  tls:
  - hosts:
    - {host}
    secretName: wildcard-korenet-cloud-tls
  rules:
  - host: {host}
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: {svc_name}
            port:
              number: 80
"""

created = 0
failed = 0
for svc in SERVICES_NEEDING_INGRESS:
    yaml_content = create_ingress_yaml(svc)
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(yaml_content)
        tmp = f.name
    try:
        r = subprocess.run([KUBECTL, "apply", "-f", tmp], capture_output=True, text=True)
        if r.returncode == 0:
            print(f"  OK: {svc}.korenet.cloud")
            created += 1
        else:
            print(f"  FAIL: {svc} -> {r.stderr.strip()}")
            failed += 1
    finally:
        os.unlink(tmp)

print(f"\nCreated: {created}  Failed: {failed}")
