"""Install KoreNet Bank-Edge client certs into every bank namespace on a cluster.

Uses the existing CA in ../KoreNet-certs/ca. Generates a per-bank client cert
where missing, then upserts the <nskey>-client-cert secret (tls.crt/tls.key/
ca.crt/client-chain.pem). Idempotent. Usage:
    python install_bank_edge_certs_fleet.py <kube-context> [--all]
"""

import hashlib
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CERTROOT = os.path.join(os.path.dirname(ROOT), "KoreNet-certs")
CACRT = os.path.join(CERTROOT, "ca", "korenet-bank-edge-client-ca.crt.pem")
CAKEY = os.path.join(CERTROOT, "ca", "korenet-bank-edge-client-ca.key.pem")


def sh(args, inp=None):
    return subprocess.run(args, input=inp, capture_output=True, text=True)


def kube(ctx, args, inp=None):
    return sh(["kubectl", "--context", ctx] + args, inp)


def ensure_cert(code, host):
    bd = os.path.join(CERTROOT, code)
    os.makedirs(bd, exist_ok=True)
    crt = os.path.join(bd, "client.crt.pem")
    key = os.path.join(bd, "client.key.pem")
    chain = os.path.join(bd, "client-chain.pem")
    if os.path.isfile(crt) and os.path.isfile(key):
        return bd, crt, key, chain
    csr = os.path.join(bd, "client.csr.pem")
    ext = os.path.join(bd, "ext.cnf")
    r = sh(
        [
            "openssl",
            "req",
            "-newkey",
            "rsa:2048",
            "-sha256",
            "-nodes",
            "-keyout",
            key,
            "-out",
            csr,
            "-subj",
            f"/C=ZA/O=Kore Collective Pty Ltd/OU=KoreNet Edge/CN=korenet-edge-client-{code.lower()}",
        ]
    )
    if r.returncode != 0:
        return None
    with open(ext, "w") as f:
        f.write(
            "basicConstraints=critical,CA:FALSE\n"
            "keyUsage=critical,digitalSignature,keyEncipherment\n"
            "extendedKeyUsage=clientAuth\n"
            f"subjectAltName=DNS:{host}\n"
        )
    r = sh(
        [
            "openssl",
            "x509",
            "-req",
            "-sha256",
            "-days",
            "730",
            "-in",
            csr,
            "-CA",
            CACRT,
            "-CAkey",
            CAKEY,
            "-CAcreateserial",
            "-out",
            crt,
            "-extfile",
            ext,
        ]
    )
    if r.returncode != 0:
        return None
    if os.path.isfile(csr):
        os.remove(csr)
    with open(chain, "w") as out:
        out.write(open(crt).read() + open(CACRT).read())
    return bd, crt, key, chain


def main():
    ctx = sys.argv[1] if len(sys.argv) > 1 else "aks-korenet-banks-southafricanorth"
    r = kube(ctx, ["get", "ns", "-o", "jsonpath={.items[*].metadata.name}"])
    if r.returncode != 0:
        raise SystemExit(f"cannot list namespaces: {r.stderr[-200:]}")
    namespaces = [n for n in r.stdout.split() if n.startswith("bank-")]
    print(f"{len(namespaces)} bank namespaces on {ctx}")
    ok = fail = 0
    for ns in sorted(namespaces):
        key = ns[len("bank-") :].replace("-", "").upper()
        host = f"{ns[len('bank-'):]}.edge.korenet.cloud"
        made = ensure_cert(key, host)
        if not made:
            print(f"  FAIL certgen {key}")
            fail += 1
            continue
        bd, crt, ckey, chain = made
        sec = f"{key.lower()}-client-cert"
        r = kube(
            ctx,
            [
                "-n",
                ns,
                "create",
                "secret",
                "generic",
                sec,
                f"--from-file=tls.crt={crt}",
                f"--from-file=tls.key={ckey}",
                f"--from-file=ca.crt={CACRT}",
                f"--from-file=client-chain.pem={chain}",
                "--dry-run=client",
                "-o",
                "yaml",
            ],
        )
        ap = kube(ctx, ["apply", "-f", "-"], r.stdout)
        if ap.returncode == 0:
            ok += 1
            print(f"  OK   {key:16s} {sec} -> {ns}")
        else:
            fail += 1
            print(f"  FAIL {key}: {ap.stderr[-120:]}")
    print(f"done: {ok} ok, {fail} fail")


if __name__ == "__main__":
    main()
