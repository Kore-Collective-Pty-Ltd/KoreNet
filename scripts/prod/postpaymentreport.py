#!/usr/bin/env python3
import argparse
import json
import os
import sys
from pathlib import Path
import requests


def main():
    parser = argparse.ArgumentParser(
        prog="postpaymentreport",
        description="Generate and download post-payment document pack by UETR/PID",
    )
    parser.add_argument("--uetr", required=True)
    parser.add_argument("--pid", required=True)
    parser.add_argument("--force-complete", action="store_true", default=True)
    args = parser.parse_args()

    # prefer KORE_VAULT_ENDPOINT and KORE_API_KEY for new env names
    base_url = (
        os.getenv("KORE_VAULT_ENDPOINT")
        or os.getenv("KORENET_API_URL")
        or "https://api.korenet.cloud"
    )
    token = (
        os.getenv("KORE_API_KEY")
        or os.getenv("KORENET_PROD_TOKEN")
        or os.getenv("JWT_BEARER")
    )
    if not token:
        print(
            "Missing KORE_API_KEY or KORENET_PROD_TOKEN or JWT_BEARER", file=sys.stderr
        )
        sys.exit(2)

    url = f"{base_url}/api/v1/postpaymentreport"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    payload = {"Uetr": args.uetr, "Pid": args.pid, "ForceComplete": args.force_complete}

    r = requests.post(url, headers=headers, data=json.dumps(payload), timeout=90)
    r.raise_for_status()
    resp = r.json()

    outdir = Path(f"./postpaymentreport_{args.uetr}_{args.pid}").resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "response.json").write_text(json.dumps(resp, indent=2))

    def download(uri, fname=None):
        if not uri:
            return
        name = fname or Path(uri).name or "file.bin"
        p = outdir / name
        try:
            with requests.get(uri, headers=headers, stream=True, timeout=120) as res:
                res.raise_for_status()
                with open(p, "wb") as f:
                    for chunk in res.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
        except Exception as e:
            print(f"warn: failed to download {uri}: {e}", file=sys.stderr)

    for a in resp.get("Artifacts", []):
        download(a.get("StorageUri"))

    download(resp.get("ConsolidatedPdfUri"), resp.get("ConsolidatedPdfFilename"))

    print(str(outdir))


if __name__ == "__main__":
    main()
