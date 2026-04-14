#!/usr/bin/env python3
"""
Python signer for Universal LICK Module
- load_pfx: load PKCS#12 (PFX) if available, fallback to a generated HMAC secret
- sign_payload: sign JSON payload and attach audit fields
- bulk_resign: resign all JSON files in input directory -> output directory
- auto_sign_and_post: sign a single JSON and optionally post to a vault endpoint

This script is intentionally conservative: if a real PFX is not available it uses an HMAC fallback.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import base64
import logging

logger = logging.getLogger("universal_lick_python")
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

try:
    # cryptography is optional; used only if PFX is present and cryptography is installed
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding

    CRYPTO_AVAILABLE = True
except Exception:
    CRYPTO_AVAILABLE = False


def load_pfx(pfx_path: str = None, password: str = None):
    """Attempt to load a PFX file and extract private key + cert. Returns a dict.
    If unavailable, returns a fallback key material for HMAC.
    """
    if pfx_path:
        p = Path(pfx_path)
        if p.exists() and CRYPTO_AVAILABLE:
            try:
                data = p.read_bytes()
                pkcs = pkcs12.load_key_and_certificates(
                    data, password.encode() if password else None
                )
                private_key = pkcs[0]
                cert = pkcs[1]
                additional = pkcs[2]
                logger.info(
                    f"Loaded PFX: {pfx_path}; cert subject: {getattr(cert, 'subject', None)}"
                )
                return {"type": "pfx", "private_key": private_key, "cert": cert}
            except Exception as e:
                logger.warning(f"PFX present but failed to load with cryptography: {e}")
        else:
            if p.exists() and not CRYPTO_AVAILABLE:
                logger.warning(
                    "PFX found but 'cryptography' not installed - falling back to HMAC mode"
                )
    # Fallback: use an HMAC secret derived from environment or random
    secret = os.getenv("UNIVERSAL_LICK_SECRET")
    if not secret:
        # deterministic fallback to prevent accidental secrets in repo: derive from project path
        secret = hashlib.sha256(str(Path.cwd()).encode("utf-8")).hexdigest()
        logger.info(
            "Using deterministic HMAC fallback key (set UNIVERSAL_LICK_SECRET to override)"
        )
    return {"type": "hmac", "secret": secret}


def sign_payload(payload: dict, key_material: dict, cert_ref: str = None) -> dict:
    """Sign the given JSON payload and return a signed payload with audit fields.
    - Adds: 'signed_at', 'cert_ref', 'signature', 'vault_proof'
    """
    payload = dict(payload)  # shallow copy
    payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    timestamp = datetime.now(timezone.utc).isoformat() + "Z"

    if key_material.get("type") == "pfx" and CRYPTO_AVAILABLE:
        private_key = key_material["private_key"]
        # use PKCS1v15 SHA256 signature for compatibility
        sig = private_key.sign(
            payload_json.encode("utf-8"), padding.PKCS1v15(), hashes.SHA256()
        )
        signature = base64.b64encode(sig).decode("ascii")
        cert_ref = cert_ref or getattr(key_material.get("cert"), "subject", "pfx-cert")
        sign_method = "pfx-pkcs1v15-sha256"
    else:
        # HMAC fallback: use secret to compute HMAC-SHA256
        secret = key_material.get("secret", "")
        hm = hashlib.pbkdf2_hmac(
            "sha256", payload_json.encode("utf-8"), secret.encode("utf-8"), 1000
        )
        signature = base64.b64encode(hm).decode("ascii")
        sign_method = "hmac-pbkdf2-sha256"

    # vault-proof: a lightweight proof field (hash of payload + signature)
    vault_proof = hashlib.sha256((payload_json + signature).encode("utf-8")).hexdigest()

    signed = {
        "payload": payload,
        "signed_at": timestamp,
        "cert_ref": cert_ref or os.getenv("UNIVERSAL_LICK_CERT_REF", "UNSET"),
        "sign_method": sign_method,
        "signature": signature,
        "vault_proof": vault_proof,
    }

    return signed


def bulk_resign(
    input_dir: str, output_dir: str, pfx_path: str = None, pfx_password: str = None
):
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    key_material = load_pfx(pfx_path, pfx_password)

    files_processed = 0
    for p in sorted(input_dir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            logger.warning(f"Skipping non-json or unreadable file: {p}")
            continue
        signed = sign_payload(
            data, key_material, cert_ref=str(pfx_path) if pfx_path else None
        )
        out_path = output_dir / p.name
        out_path.write_text(
            json.dumps(signed, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        files_processed += 1
        logger.info(f"Signed: {p} -> {out_path}")

    logger.info(f"Bulk resign complete: {files_processed} files processed")
    return files_processed


def auto_sign_and_post(
    file_path: str,
    output_dir: str = "signed_transactions",
    pfx_path: str = None,
    pfx_password: str = None,
    post_to_vault: bool = False,
):
    p = Path(file_path)
    if not p.exists():
        logger.error(f"File not found: {file_path}")
        return False
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        logger.error(f"Failed to read JSON {file_path}: {e}")
        return False

    key_material = load_pfx(pfx_path, pfx_password)
    signed = sign_payload(
        data, key_material, cert_ref=str(pfx_path) if pfx_path else None
    )

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / p.name
    out_path.write_text(
        json.dumps(signed, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info(f"Auto-signed file saved: {out_path}")

    # Optionally post to vault (safe by default: disabled unless env or arg set)
    vault_url = os.getenv("UNIVERSAL_LICK_VAULT_URL")
    if post_to_vault or vault_url:
        # For safety, we don't perform an actual network post unless UNIVERSAL_LICK_ALLOW_POST=1
        allow = os.getenv("UNIVERSAL_LICK_ALLOW_POST") == "1"
        if not allow:
            logger.warning(
                "Vault posting disabled (set UNIVERSAL_LICK_ALLOW_POST=1 to enable)"
            )
            return True
        try:
            import requests

            headers = {"Content-Type": "application/json"}
            resp = requests.post(
                vault_url or "", data=json.dumps(signed), headers=headers, timeout=10
            )
            logger.info(f"Posted to vault: {vault_url}, status: {resp.status_code}")
            return resp.status_code == 200
        except Exception as e:
            logger.error(f"Failed to post to vault: {e}")
            return False

    return True


def main():
    parser = argparse.ArgumentParser(description="Universal LICK Python signer")
    sub = parser.add_subparsers(dest="mode", required=True)

    p_bulk = sub.add_parser("bulk", help="Bulk resign all transactions")
    p_bulk.add_argument("--input-dir", default="transactions")
    p_bulk.add_argument("--output-dir", default="signed_transactions")
    p_bulk.add_argument("--pfx", default=os.getenv("UNIVERSAL_LICK_PFX"))
    p_bulk.add_argument("--pfx-pass", default=os.getenv("UNIVERSAL_LICK_PFX_PASS"))

    p_live = sub.add_parser("live", help="Sign single transaction and optionally post")
    p_live.add_argument("file", help="Transaction JSON file to sign")
    p_live.add_argument("--output-dir", default="signed_transactions")
    p_live.add_argument("--pfx", default=os.getenv("UNIVERSAL_LICK_PFX"))
    p_live.add_argument("--pfx-pass", default=os.getenv("UNIVERSAL_LICK_PFX_PASS"))
    p_live.add_argument(
        "--post",
        action="store_true",
        help="Post signed transaction to vault (requires env allow flag)",
    )

    args = parser.parse_args()

    if args.mode == "bulk":
        bulk_resign(args.input_dir, args.output_dir, args.pfx, args.pfx_pass)
    elif args.mode == "live":
        auto_sign_and_post(
            args.file, args.output_dir, args.pfx, args.pfx_pass, post_to_vault=args.post
        )


if __name__ == "__main__":
    main()
