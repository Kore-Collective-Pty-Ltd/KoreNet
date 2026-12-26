"""KoreNet Bank-Edge Client CA + per-bank client certificates.

Real artifacts for the 777-chain evidence path. Output goes OUTSIDE the repo
(../KoreNet-certs) so private keys are never committed. Generates:
  - KoreNet Bank-Edge Client CA (RSA-4096, SHA-256, 10y, pathlen:1)
  - per-bank client certs (RSA-2048, 24mo, clientAuth EKU, SAN = edge host)
and emits sha256 fingerprints for evidence references.
"""

import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CERTROOT = os.path.join(os.path.dirname(ROOT), "KoreNet-certs")

BANKS = [
    ("BOJPJPJT", "boj.edge.korenet.cloud"),
    ("BOTKJPJT", "mufg.edge.korenet.cloud"),
    ("MHCBJPJT", "mizuho.edge.korenet.cloud"),
    ("SMBCJPJT", "smbc.edge.korenet.cloud"),
    ("BBVAESMM", "bbva.edge.korenet.cloud"),
    ("CSCHUS6S", "charles-schwab-ny.edge.korenet.cloud"),
    ("REVONL22", "revolut.edge.korenet.cloud"),
    ("SDSBSZMB", "swazi-bank.edge.korenet.cloud"),
    ("ABNANL2A", "abn-amro.edge.korenet.cloud"),
]


def sh(args):
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"FAIL {' '.join(args[:3])}: {r.stderr[-300:]}")


def sha256_file(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    ca_dir = os.path.join(CERTROOT, "ca")
    os.makedirs(ca_dir, exist_ok=True)
    cakey = os.path.join(ca_dir, "korenet-bank-edge-client-ca.key.pem")
    cacrt = os.path.join(ca_dir, "korenet-bank-edge-client-ca.crt.pem")
    if not os.path.isfile(cacrt):
        sh(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:4096",
                "-sha256",
                "-days",
                "3650",
                "-nodes",
                "-keyout",
                cakey,
                "-out",
                cacrt,
                "-subj",
                "/C=ZA/O=Kore Collective Pty Ltd/OU=KoreNet Treasury Operations/CN=KoreNet Bank-Edge Client CA",
                "-addext",
                "basicConstraints=critical,CA:TRUE,pathlen:1",
                "-addext",
                "keyUsage=critical,digitalSignature,keyCertSign,cRLSign",
            ]
        )
    evidence = {
        "ca": {
            "cert": cacrt,
            "sha256": sha256_file(cacrt),
            "subject": "CN=KoreNet Bank-Edge Client CA, OU=KoreNet Treasury Operations, O=Kore Collective Pty Ltd, C=ZA",
        },
        "banks": {},
    }
    for code, host in BANKS:
        bd = os.path.join(CERTROOT, code)
        os.makedirs(bd, exist_ok=True)
        key = os.path.join(bd, "client.key.pem")
        crt = os.path.join(bd, "client.crt.pem")
        chain = os.path.join(bd, "client-chain.pem")
        if not os.path.isfile(crt):
            csr = os.path.join(bd, "client.csr.pem")
            ext = os.path.join(bd, "ext.cnf")
            sh(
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
            with open(ext, "w") as f:
                f.write(
                    "basicConstraints=critical,CA:FALSE\n"
                    "keyUsage=critical,digitalSignature,keyEncipherment\n"
                    "extendedKeyUsage=clientAuth\n"
                    f"subjectAltName=DNS:{host}\n"
                )
            sh(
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
                    cacrt,
                    "-CAkey",
                    cakey,
                    "-CAcreateserial",
                    "-out",
                    crt,
                    "-extfile",
                    ext,
                ]
            )
            os.remove(csr)
        with open(chain, "w") as out:
            out.write(open(crt).read() + open(cacrt).read())
        evidence["banks"][code] = {
            "cert": crt,
            "chain": chain,
            "sha256": sha256_file(crt),
            "san": host,
        }
        print(f"  {code}: sha256 {evidence['banks'][code]['sha256'][:16]}...")
    ep = os.path.join(CERTROOT, "evidence.json")
    with open(ep, "w") as f:
        json.dump(evidence, f, indent=2)
    print(f"PKI complete -> {CERTROOT}; evidence manifest: {ep}")


if __name__ == "__main__":
    main()
