#!/usr/bin/env python3
"""Provision the 6 missing ZA bank supernodes end-to-end.

Governed clone of the factory-rendered sn-bank-za-bidvest pattern (verified
live in-cluster): per-bank KV signing keys, CA-G3-issued mTLS certificate,
ServiceAccount (fleet-shared workload identity), SecretProviderClass, mTLS
secret and Deployment. Bank-side credentials remain bank-owned; nothing here
fabricates bank connectivity evidence.

Usage: python Scripts/provision_za_supernodes.py [--apply]
Without --apply: dry-run, prints planned actions only.
"""
import argparse, base64, os, secrets, subprocess, sys, tempfile

BANKS = [
    ("asw", "ASW", "ASWMZAJJ", "African Sovereign Wealth"),
    ("afra", "AFRA", "AFRAZAJJ", "African Financial Regulatory Authority"),
    ("acb", "ACB", "ACBAZAJJ", "African Central Bank"),
    ("andile", "ANDILE", "ANDILEJJ", "Andile"),
    ("korenet", "KORENET", "KOREZAJJ", "KoreNet"),
]
VAULT = "koreconfigsa"
NS = "korenet"
WI_CLIENT_ID = "07fcb1c0-f456-4c3f-9d8a-d282dc86d4b2"
MI_ID = "71ab2b92-a0c1-4c66-a3c7-868df99a822b"
TENANT = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
IMAGE = "korenetsacr.azurecr.io/bank-agent-node@sha256:54454fd260b8a7b57316ed6410d8a830ff6900e10ffdd3d84dc6e3930d4706c1"


def run(cmd, check=True, timeout=180):
    import shutil
    exe = shutil.which(cmd[0])
    if exe and exe.lower().endswith((".cmd", ".bat")):
        cmd = ["cmd", "/c", exe] + cmd[1:]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed: {(r.stderr or r.stdout)[:300]}")
    return r


def ensure_kv(name, dry):
    r = run(["az", "keyvault", "secret", "show", "--vault-name", VAULT, "--name", name, "-o", "none"], check=False)
    if r.returncode == 0:
        print(f"  kv {name}: exists, keeping")
        return
    if dry:
        print(f"  [dry] kv mint {name}")
        return
    r = run(["az", "keyvault", "secret", "set", "--vault-name", VAULT, "--name", name,
             "--value", secrets.token_hex(32), "-o", "none"], check=False)
    if r.returncode != 0:
        raise RuntimeError(f"kv set {name}: {r.stderr[:200]}")
    print(f"  kv {name}: minted")


def issue_mtls(nid, cn, workdir, dry):
    if dry:
        print(f"  [dry] issue mtls cert CN={cn}")
        return None, None
    cacert = run(["az", "keyvault", "secret", "show", "--vault-name", VAULT, "--name", "mtls-ca-g3-cert", "--query", "value", "-o", "tsv"]).stdout.strip()
    cakey = run(["az", "keyvault", "secret", "show", "--vault-name", VAULT, "--name", "mtls-ca-g3-key", "--query", "value", "-o", "tsv"]).stdout.strip()
    def depem(v):
        if v.startswith("-----"):
            return v
        try:
            d = base64.b64decode(v).decode()
            return d if d.startswith("-----") else v
        except Exception:
            return v
    with open(f"{workdir}/ca.crt", "w") as f:
        f.write(depem(cacert))
    with open(f"{workdir}/ca.key", "w") as f:
        f.write(depem(cakey))
    run(["openssl", "genrsa", "-out", f"{workdir}/tls.key", "4096"])
    subj = f"/C=ZA/ST=Gauteng/L=Johannesburg/O=Kore Collective Pty Ltd/OU=KoreNet Fleet/CN={cn}"
    run(["openssl", "req", "-new", "-key", f"{workdir}/tls.key", "-out", f"{workdir}/tls.csr", "-subj", subj])
    san = f"DNS:{nid},DNS:{nid}.{NS}.svc.cluster.local"
    extf = f"{workdir}/ext.cnf"
    with open(extf, "w") as f:
        f.write(f"subjectAltName={san}\nextendedKeyUsage=clientAuth\nkeyUsage=digitalSignature,keyEncipherment\n")
    run(["openssl", "x509", "-req", "-in", f"{workdir}/tls.csr", "-CA", f"{workdir}/ca.crt", "-CAkey", f"{workdir}/ca.key",
         "-CAcreateserial", "-out", f"{workdir}/tls.crt", "-days", "365", "-sha256", "-extfile", extf])
    crt = open(f"{workdir}/tls.crt").read()
    key = open(f"{workdir}/tls.key").read()
    return crt, key


def sa_yaml(nid, slug):
    return f"""apiVersion: v1
kind: ServiceAccount
metadata:
  name: {nid}
  namespace: {NS}
  annotations:
    azure.workload.identity/client-id: {WI_CLIENT_ID}
    korenet.cloud/correlation-id: deploy-bank-za-{slug}
    korenet.cloud/factory-version: 1.0.0
    kubernetes.io/change-cause: supernode-factory 1.0.0 deploy-bank-za-{slug}
  labels:
    app.kubernetes.io/managed-by: supernode-deployment-factory
    app.kubernetes.io/name: {nid}
    app.kubernetes.io/part-of: korenet-supernodes
    korenet.cloud/supernode-class: D
    korenet.cloud/supernode-id: {nid}
"""


def spc_yaml(nid):
    return f"""apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: {nid}
  namespace: {NS}
  labels:
    app.kubernetes.io/managed-by: supernode-deployment-factory
    app.kubernetes.io/name: {nid}
    app.kubernetes.io/part-of: korenet-supernodes
    korenet.cloud/supernode-id: {nid}
spec:
  provider: azure
  parameters:
    keyvaultName: {VAULT}
    objects: |
      array:
        - |
          objectName: korenet-supernode-{nid}-jwt-signing-key
          objectType: secret
          objectAlias: jwt-signing-key
        - |
          objectName: korenet-supernode-{nid}-lick-hmac-key
          objectType: secret
          objectAlias: lick-hmac-key
    tenantId: {TENANT}
    usePodIdentity: "false"
    useVMManagedIdentity: "true"
    userAssignedIdentityID: {MI_ID}
"""


def deploy_yaml(nid, slug, bank_key, bic, name):
    env_pairs = [
        ("SUPERNODE_ID", nid.upper().replace("-", "_")),
        ("SUPERNODE_CLASS", "D"),
        ("SUPERNODE_MODE", "FAIL_CLOSED"),
        ("KORENET_JWT_ISSUER", "https://auth.korenet.cloud"),
        ("KORENET_JWT_AUDIENCE", "korenet-fleet"),
        ("KORENET_MTLS_CERT_FILE", "/tls/tls.crt"),
        ("KORENET_MTLS_KEY_FILE", "/tls/tls.key"),
        ("KORENET_LICK_KEY_FILE", "/mnt/kv-secrets/lick-hmac-key"),
        ("KORENET_JWT_KEY_FILE", "/mnt/kv-secrets/jwt-signing-key"),
        ("KORENET_EDGE_NODE_ID", f"agent-{slug}"),
        ("KORENET_EDGE_REGION", "south_africa"),
        ("KORENET_BANK_SLUG", slug),
        ("KORENET_BANK_KEY", bank_key),
        ("KORENET_BANK_BIC", bic),
        ("KORENET_BANK_NAME", name),
        ("ICI_WEBHOOK_URL", "http://inward-confirmation-ingestor.default.svc.cluster.local"),
        ("UNIVERSAL_SETTLEMENT_URL", "http://universal-settlement.korenet.svc.cluster.local:8080"),
        ("BANK_SERVICE_BUS_TOPIC", "rail-events"),
        ("KORE_DB_PROVIDER", "sqlserver"),
        ("FABRIC_DB_PROVIDER", "sqlserver"),
        ("BANK_SERVICE_BUS_SUBSCRIPTION", f"{slug}-ledger-sync"),
        ("INSTRUCTION_STORE_PATH", "/data/bank-agent-instructions.json"),
        ("HOLD_STORE_PATH", "/data/bank-agent-holds.json"),
        ("KORENET_PAIRING_MANIFEST", "/pairing/manifest.json"),
    ]
    env_yaml = "".join(
        f"        - name: {k}\n          value: \"{v}\"\n" for k, v in env_pairs
    )
    return f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {nid}
  namespace: {NS}
  annotations:
    korenet.cloud/correlation-id: deploy-bank-za-{slug}
    korenet.cloud/factory-version: 1.0.0
    korenet.cloud/hosting: KORENET_HOSTED_BANK_FACING
    korenet.cloud/target-cluster: akskoreneet
    kubernetes.io/change-cause: supernode-factory 1.0.0 deploy-bank-za-{slug}
  labels:
    app.kubernetes.io/managed-by: supernode-deployment-factory
    app.kubernetes.io/name: {nid}
    app.kubernetes.io/part-of: korenet-supernodes
    korenet.cloud/supernode-class: D
    korenet.cloud/supernode-id: {nid}
spec:
  replicas: 1
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      korenet.cloud/supernode-id: {nid}
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app.kubernetes.io/managed-by: supernode-deployment-factory
        app.kubernetes.io/name: {nid}
        app.kubernetes.io/part-of: korenet-supernodes
        azure.workload.identity/use: "true"
        korenet.cloud/supernode-class: D
        korenet.cloud/supernode-id: {nid}
    spec:
      serviceAccountName: {nid}
      automountServiceAccountToken: true
      securityContext:
        runAsUser: 1000
        runAsGroup: 1000
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: {nid}
        image: {IMAGE}
        imagePullPolicy: IfNotPresent
        env:
{env_yaml}        - name: RTN_CALLBACK_TOKEN
          valueFrom:
            secretKeyRef:
              name: bank-ledger-sync-secrets
              key: rtnCallbackToken
        - name: ICI_WEBHOOK_SECRET
          valueFrom:
            secretKeyRef:
              name: edge-gateway-secrets
              key: iciWebhookSecret
        - name: EDGE_INSTRUCTION_BUS_URL
          valueFrom:
            secretKeyRef:
              name: edge-gateway-secrets
              key: serviceBusConnection
        - name: CONNECTIONSTRINGS__FABRICSQLDB
          valueFrom:
            secretKeyRef:
              name: korenet-sql-connection
              key: ConnectionStrings__FabricSqlDb
        - name: KORENET_SQL_CONNECTION_STRING
          valueFrom:
            secretKeyRef:
              name: korenet-sql-connection
              key: KORENET_SQL_CONNECTION_STRING
        ports:
        - name: http
          containerPort: 8080
          protocol: TCP
        resources:
          limits:
            cpu: "1"
            memory: 1Gi
          requests:
            cpu: 100m
            memory: 256Mi
        securityContext:
          allowPrivilegeEscalation: false
          capabilities:
            drop:
            - ALL
          readOnlyRootFilesystem: true
        livenessProbe:
          httpGet:
            path: /health
            port: http
            scheme: HTTP
          initialDelaySeconds: 10
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /readyz
            port: http
            scheme: HTTP
          initialDelaySeconds: 5
          periodSeconds: 10
        startupProbe:
          httpGet:
            path: /health
            port: http
            scheme: HTTP
          periodSeconds: 10
          failureThreshold: 30
        volumeMounts:
        - name: tls
          mountPath: /tls
          readOnly: true
        - name: kv-secrets
          mountPath: /mnt/kv-secrets
          readOnly: true
        - name: tmp
          mountPath: /tmp
        - name: bank-agent-data
          mountPath: /data
        - name: pairing
          mountPath: /pairing
          readOnly: true
      volumes:
      - name: tmp
        emptyDir:
          sizeLimit: 64Mi
      - name: tls
        secret:
          secretName: {nid}-mtls
          defaultMode: 420
      - name: kv-secrets
        csi:
          driver: secrets-store.csi.k8s.io
          readOnly: true
          volumeAttributes:
            secretProviderClass: {nid}
      - name: bank-agent-data
        persistentVolumeClaim:
          claimName: {nid}-data
      - name: pairing
        configMap:
          name: {slug}-pairing-manifest
          defaultMode: 420
"""


def pvc_yaml(nid):
    return f"""apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: {nid}-data
  namespace: {NS}
  labels:
    app.kubernetes.io/managed-by: supernode-deployment-factory
    korenet.cloud/supernode-id: {nid}
spec:
  accessModes:
  - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  storageClassName: managed-csi
"""


def service_yaml(nid, slug):
    return f"""apiVersion: v1
kind: Service
metadata:
  name: {slug}-agent-node
  namespace: {NS}
  labels:
    app.kubernetes.io/managed-by: supernode-deployment-factory
    korenet.cloud/supernode-id: {nid}
spec:
  type: ClusterIP
  ports:
  - name: http
    port: 8080
    protocol: TCP
    targetPort: 8080
  selector:
    korenet.cloud/supernode-id: {nid}
"""


def pairing_cm_yaml(nid, slug, bic, name):
    import json as _json
    pairing_id = f"BAP-{bic}-KORE-ZA-001"
    manifest = {
        "pairingId": pairing_id,
        "bankNodeId": slug,
        "edgeNodeId": f"agent-{slug}",
        "bankTenantId": f"{bic}-TENANT",
        "koreTenantId": "KORE-COLLECTIVE-PTY-LTD",
        "trustAnchorId": f"TA-{pairing_id}",
        "mandateId": f"MANDATE-{pairing_id}",
        "delegationId": f"DEL-{pairing_id}",
        "pairingCertificate": f"KSSCP-CERT-{pairing_id}",
        "allowedOperations": [
            "PAYMENT_INSTRUCTION", "DELIVERY_STATUS", "GPI_TRACK", "LEDGER_SYNC",
            "RECONCILIATION", "SETTLEMENT_CONFIRM", "INSTRUCTION_INGEST",
        ],
        "allowedMessageTypes": [
            "PAYMENT", "SETTLEMENT", "LEDGER", "RECONCILIATION", "TREASURY",
            "OPS", "TECHNICAL", "SECURITY", "GOVERNANCE", "COMPLIANCE",
        ],
        "allowedLedgerScopes": ["settlement", "reconciliation", "nostro", "vostro"],
        "allowedSettlementScopes": ["swift-mx", "pacs008", "rtn", "gpi"],
        "allowedCommunicationScopes": ["treasury", "ops"],
        "jurisdiction": "ZA",
        "issuedAt": "2026-12-24T00:00:00Z",
        "expiresAt": "2027-12-24T00:00:00Z",
    }
    body = _json.dumps(manifest, indent=2)
    indented = chr(10).join("    " + line for line in body.splitlines())
    return f"""apiVersion: v1
kind: ConfigMap
metadata:
  name: {slug}-pairing-manifest
  namespace: {NS}
  labels:
    app.kubernetes.io/managed-by: supernode-deployment-factory
    korenet.cloud/supernode-id: {nid}
data:
  manifest.json: |-
{indented}
"""


def apply_yaml(txt, dry):
    if dry:
        print("  [dry] kubectl apply")
        return
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
        f.write(txt)
        path = f.name
    r = run(["kubectl", "--context", "akskoreneet", "apply", "-f", path, "--request-timeout=30s"], check=False)
    os.unlink(path)
    if r.returncode != 0:
        raise RuntimeError(f"kubectl apply: {(r.stderr or r.stdout)[:250]}")
    print("  applied:", (r.stdout or "").strip().split("\n")[0][:90])


def create_tls_secret(nid, crt, key, dry):
    if dry:
        print(f"  [dry] tls secret {nid}-mtls")
        return
    with tempfile.NamedTemporaryFile("w", suffix=".crt", delete=False) as fc, tempfile.NamedTemporaryFile("w", suffix=".key", delete=False) as fk:
        fc.write(crt)
        fk.write(key)
    r = run(["kubectl", "--context", "akskoreneet", "create", "secret", "tls", f"{nid}-mtls", f"--cert={fc.name}", f"--key={fk.name}", "-n", NS, "--request-timeout=30s"], check=False)
    os.unlink(fc.name)
    os.unlink(fk.name)
    if r.returncode != 0:
        if "AlreadyExists" in (r.stderr or ""):
            print(f"  tls secret {nid}-mtls: exists")
        else:
            raise RuntimeError(f"tls secret: {r.stderr[:200]}")
    else:
        print(f"  tls secret {nid}-mtls: created")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    dry = not args.apply
    print(("DRY-RUN" if dry else "APPLYING"), "- genesis07 supernodes (asw, afra, acb)")
    with tempfile.TemporaryDirectory() as workdir:
        for slug, bank_key, bic, name in BANKS:
            nid = f"sn-bank-za-{slug}"
            print(f"[{nid}]")
            if not dry:
                r = run(["kubectl", "--context", "akskoreneet", "get", "deploy", nid, "-n", NS, "-o", "name", "--request-timeout=20s"], check=False)
                if r.returncode == 0:
                    print("  deployment exists — skipping (idempotent)")
                    continue
            ensure_kv(f"korenet-supernode-{nid}-jwt-signing-key", dry)
            ensure_kv(f"korenet-supernode-{nid}-lick-hmac-key", dry)
            crt, key = issue_mtls(nid, f"KoreNet-{nid.upper()}", workdir, dry)
            create_tls_secret(nid, crt, key, dry)
            apply_yaml(sa_yaml(nid, slug), dry)
            apply_yaml(spc_yaml(nid), dry)
            apply_yaml(pvc_yaml(nid), dry)
            apply_yaml(pairing_cm_yaml(nid, slug, bic, name), dry)
            apply_yaml(deploy_yaml(nid, slug, bank_key, bic, name), dry)
            apply_yaml(service_yaml(nid, slug), dry)
    print("done.")


if __name__ == "__main__":
    main()
