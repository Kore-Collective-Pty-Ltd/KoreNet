"""
CLI-enabled mt199 sender with Key Vault and TLS client certificate support.

Features added compared to the previous version:
- Optional integration with Azure Key Vault to fetch PFX bytes and/or the PFX password
  (uses DefaultAzureCredential so Managed Identity works in Azure-hosted environments)
- Helper to extract PFX (PKCS#12) into temporary PEM files (cert + private key)
  and use them as a client TLS certificate when calling the SWIFT API via requests
- CLI flags to enable Key Vault usage and to opt into using the exported client cert

Notes:
- To use Key Vault features install: azure-identity, azure-keyvault-secrets
  e.g. python -m pip install azure-identity azure-keyvault-secrets
- Default behaviour remains file-based PFX and no client TLS cert unless requested.
"""

import argparse
import base64
import datetime
import json
import os
import sys
import tempfile
import time
import traceback
from datetime import timezone
from typing import Optional, Tuple

import requests
from OpenSSL import crypto

# W7-SCRIPTS-SWEEP: durable idempotency on the SWIFT MT199 POST.
# Claim on the stable transactionId; the MT199 body embeds a signature
# timestamp line which is stripped from the instruction hash so a rerun
# replays as idempotent rather than conflicting.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from payment_idempotency import PaymentGuard, record_script_decision
except ImportError:  # pragma: no cover - shared module absent
    PaymentGuard = None
    record_script_decision = None

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None and PaymentGuard is not None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _mt199_instruction(mt199_text: str, tx_id: str) -> dict:
    stable_body = "\n".join(
        line for line in mt199_text.splitlines()
        if not line.startswith("Timestamp:"))
    return {"transactionId": tx_id, "mt199": stable_body}

# Optional Azure imports guarded at runtime
try:
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient

    AZURE_AVAILABLE = True
except Exception:
    AZURE_AVAILABLE = False

# === CONFIGURATION (defaults can be overridden by environment variables or CLI args) ===
PFX_PATH = os.environ.get("PFX_PATH", "korenet_superadmin.pfx")
PFX_PASSWORD = os.environ.get("PFX_PASSWORD")
TX_FOLDER = os.environ.get("TX_FOLDER", "./transactions")
SIGNED_FOLDER = os.environ.get("SIGNED_FOLDER", "./signed_transactions")
MT199_OUTPUT = os.environ.get("MT199_OUTPUT", "./mt199_ready")
LOG_FOLDER = os.environ.get("LOG_FOLDER", "./logs")

# Example SWIFT API endpoint (replace with your HSBC endpoint or set SWIFT_API_URL env var)
SWIFT_API_URL = os.environ.get("SWIFT_API_URL", "https://api.hsbc.com/swift/send_mt199")

MAX_RETRIES = int(os.environ.get("MAX_RETRIES", "3"))
RETRY_DELAY = int(
    os.environ.get("RETRY_DELAY", "5")
)  # seconds base delay between retries


# === AZURE KEY VAULT HELPERS ===
def get_secret_from_keyvault(vault_name: str, secret_name: str) -> str:
    """Fetch a secret's value from Azure Key Vault using DefaultAzureCredential.

    Returns the secret value as a string. Raises RuntimeError if azure sdk not available
    or the fetch fails.
    """
    if not AZURE_AVAILABLE:
        raise RuntimeError(
            "Azure SDK packages not installed (azure-identity, azure-keyvault-secrets)"
        )

    vault_url = f"https://{vault_name}.vault.azure.net"
    cred = DefaultAzureCredential()
    client = SecretClient(vault_url=vault_url, credential=cred)
    secret = client.get_secret(secret_name)
    return secret.value


# === PFX / PEM helpers ===
def extract_pfx_to_pems_from_bytes(
    pfx_bytes: bytes, password: Optional[str]
) -> Tuple[str, str]:
    """Extracts PFX bytes to two temporary files (cert.pem, key.pem) and returns their paths.

    Caller is responsible for removing the temporary files when finished.
    """
    # Try pyOpenSSL first (common), fall back to cryptography if load_pkcs12 isn't present
    try:
        p12 = crypto.load_pkcs12(
            pfx_bytes, password.encode() if password is not None else None
        )
        cert_pem = crypto.dump_certificate(crypto.FILETYPE_PEM, p12.get_certificate())
        key_pem = crypto.dump_privatekey(crypto.FILETYPE_PEM, p12.get_privatekey())
    except AttributeError:
        # fallback using cryptography
        try:
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.serialization import (
                pkcs12 as pkcs12_loader,
            )
        except Exception as e:
            raise RuntimeError(
                "Neither pyOpenSSL PKCS12 nor cryptography PKCS12 loader available: %s"
                % e
            )

        key_obj, cert_obj, add_certs = pkcs12_loader.load_key_and_certificates(
            pfx_bytes, password.encode() if password is not None else None
        )
        if cert_obj is None or key_obj is None:
            raise RuntimeError(
                "Failed to load key/certificate from PFX using cryptography"
            )

        cert_pem = cert_obj.public_bytes(serialization.Encoding.PEM)
        key_pem = key_obj.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )

    # create temporary files for cert and key
    cert_file = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
    key_file = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")

    cert_file.write(cert_pem)
    cert_file.flush()
    cert_file.close()

    key_file.write(key_pem)
    key_file.flush()
    key_file.close()

    return cert_file.name, key_file.name


def extract_pfx_to_pems_from_file(
    pfx_path: str, password: Optional[str]
) -> Tuple[str, str]:
    with open(pfx_path, "rb") as f:
        pfx_bytes = f.read()
    return extract_pfx_to_pems_from_bytes(pfx_bytes, password)


# === LOAD PFX CERTIFICATE (file-based fallback) ===
def load_pfx(pfx_path: str, password: str) -> Tuple[object, object]:
    """Load PKCS#12 (PFX) file and return private key and certificate.

    Returns: (private_key, cert) or raises exception on failure.
    """
    with open(pfx_path, "rb") as f:
        pfx_data = f.read()

    pfx = crypto.load_pkcs12(
        pfx_data, password.encode() if password is not None else None
    )
    return pfx.get_privatekey(), pfx.get_certificate()


# === SIGN TRANSACTION PAYLOAD ===
def sign_payload(tx: dict, private_key: object, cert: object) -> dict:
    message = json.dumps(tx, sort_keys=True).encode("utf-8")
    signature = crypto.sign(private_key, message, "sha256")
    tx["signature"] = {
        "automation": True,
        "algorithm": "RSA-SHA256",
        "certType": "PKCS12",
        "certRef": getattr(cert.get_subject(), "CN", None) or str(cert.get_subject()),
        "signedHash": base64.b64encode(signature).decode(),
        "timestamp": datetime.datetime.now(timezone.utc).isoformat() + "Z",
    }
    return tx


# === VALIDATE TRANSACTION ===
def validate_tx(tx: dict) -> list:
    """Return a list of validation issues (empty if valid)."""
    issues = []
    if "signature" not in tx:
        issues.append("Missing signature")

    dest = tx.get("transaction", {}).get("destination", {})
    if not dest.get("vaultId"):
        issues.append("Missing vaultId")
    if not dest.get("pid"):
        issues.append("Missing pid")

    if "transaction" not in tx:
        issues.append("Missing transaction object")
    else:
        if not tx["transaction"].get("koreId"):
            issues.append("Missing koreId")
        if not tx["transaction"].get("amount"):
            issues.append("Missing amount")
        if not tx["transaction"].get("currency"):
            issues.append("Missing currency")

    return issues


# === PREPARE MT199 FORMAT ===
def prepare_mt199(tx: dict) -> str:
    t = tx.get("transaction", {})
    dest = t.get("destination", {})
    uetr = t.get("uetr") or t.get("UETR") or t.get("uetR") or ""
    mt_lines = [
        f"KoreID: {t.get('koreId', '')}",
        f"UETR: {uetr}",
        f"Amount: {t.get('amount', '')} {t.get('currency', '')}",
        f"VaultID: {dest.get('vaultId', '')}",
        f"PID: {dest.get('pid', '')}",
        f"Timestamp: {tx.get('signature', {}).get('timestamp', 'N/A')}",
        f"SignedHash: {tx.get('signature', {}).get('signedHash', 'N/A')}",
    ]
    return "\n".join(mt_lines)


# === SEND TO HSBC SWIFT API ===
def send_mt199(
    mt199_text: str,
    tx_id: str,
    client_cert: Optional[Tuple[str, str]] = None,
    verify: bool = True,
) -> Tuple[bool, str]:
    headers = {"Content-Type": "application/json"}
    payload = {"mt199": mt199_text, "transactionId": tx_id}

    # W7: durable claim before the first dispatch attempt. Retries inside
    # this call are the same attempt; a rerun of the script re-claims.
    _guard = _get_payment_guard()
    _pid = f"MT199-SEND:{tx_id}"
    _instruction = _mt199_instruction(mt199_text, tx_id)
    _claimed = False
    if _guard is not None:
        try:
            _claim = _guard.claim(_pid, _instruction,
                                  channel="swift-mt199")
        except Exception as exc:
            return False, f"IDEMPOTENCY_GUARD {type(exc).__name__}:{exc}"
        if _claim.status == "duplicate":
            return True, ("dedupe: identical MT199 already acknowledged on "
                          "a prior run — not resubmitted "
                          "(canonicalEvidenceClass=None)")
        if _claim.status == "indeterminate":
            return False, ("IDEMPOTENCY_GUARD IndeterminateSubmission: "
                           "prior attempt outcome unknown — reconcile, "
                           "never auto-resubmit")
        _claimed = True

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            # pass client_cert (cert_file, key_file) to requests if provided to enable TLS client auth
            response = requests.post(
                SWIFT_API_URL,
                json=payload,
                headers=headers,
                timeout=30,
                cert=client_cert,
                verify=verify,
            )
            if response.status_code == 200:
                print(f"✔ MT199 {tx_id} successfully sent to HSBC")
                if _claimed:
                    try:
                        _guard.finish(_pid, _instruction, "acknowledged",
                                      detail="HTTP 200")
                    except Exception:
                        pass
                    if record_script_decision is not None:
                        record_script_decision(
                            scope=f"MT199-SEND:{tx_id}",
                            decision="accept_for_purpose",
                            rule_id="SWIFT_MT199_SUBMISSION",
                            evidence_ref=f"mt199-response:{response.text[:120]}",
                            next_authorised_action=(
                                "await bank-side delivery/credit advice — "
                                "MT199 acceptance is transport evidence "
                                "only, not beneficiary credit evidence"),
                            service="mt199_sender",
                        )
                return True, response.text
            else:
                print(
                    f"⚠ Attempt {attempt}: Failed to send MT199 {tx_id}, status {response.status_code}"
                )
                msg = f"Status: {response.status_code} Body: {response.text}"
        except Exception as e:
            msg = f"Exception sending MT199 {tx_id}: {e}\n{traceback.format_exc()}"
            print(f"⚠ Attempt {attempt}: {e}")

        sleep_for = RETRY_DELAY * attempt
        time.sleep(sleep_for)

    if _claimed:
        try:
            _guard.finish(_pid, _instruction, "indeterminate",
                          detail=f"all {MAX_RETRIES} attempts failed — "
                                 "outcome unknown")
        except Exception:
            pass
    return False, msg


# === LOGGING ===
def log_transaction(tx_id: str, status: str, msg: str) -> None:
    log_file = os.path.join(LOG_FOLDER, f"{tx_id}.log")
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(
            f"{datetime.datetime.now(timezone.utc).isoformat()} - Status: {status}\n{msg}\n\n"
        )
    print(f"Logged {tx_id} -> {log_file}")


# === MAIN PROCESS ===
def process_transactions(
    pfx_path: Optional[str],
    pfx_password: Optional[str],
    tx_folder: str,
    signed_folder: str,
    mt199_output: str,
    swift_api_url: str,
    dry_run: bool = False,
    client_cert: Optional[Tuple[str, str]] = None,
) -> None:
    # If the caller passed pfx_path/password as None but wants to sign, we will fail fast when signing is required.
    # Load private key and cert only when needed.
    pkey = cert = None
    if pfx_path and pfx_password is not None:
        try:
            pkey, cert = load_pfx(pfx_path, pfx_password)
        except Exception as e:
            print(f"❌ Failed to load PFX {pfx_path}: {e}")
            raise

    # Set the SWIFT API URL for this run
    global SWIFT_API_URL
    old_url = SWIFT_API_URL
    SWIFT_API_URL = swift_api_url

    try:
        for file in os.listdir(tx_folder):
            if not file.lower().endswith(".json"):
                continue

            path = os.path.join(tx_folder, file)
            try:
                with open(path, encoding="utf-8") as f:
                    tx = json.load(f)
            except Exception as e:
                print(f"❌ Failed to read/parse {path}: {e}")
                log_transaction(file, "Failure", f"Failed to read/parse: {e}")
                continue

            try:
                issues = validate_tx(tx)

                non_sig_issues = [i for i in issues if i != "Missing signature"]
                if non_sig_issues:
                    msg = f"Validation issues (fatal): {non_sig_issues}"
                    print(f"⚠ {file}: {msg}")
                    log_transaction(
                        tx.get("transaction", {}).get("koreId", file),
                        "ValidationFailure",
                        msg,
                    )
                    signed_path = os.path.join(signed_folder, file)
                    with open(signed_path, "w", encoding="utf-8") as f:
                        json.dump(tx, f, indent=2)
                    continue

                # Sign if needed
                if "signature" not in tx:
                    if pkey is None or cert is None:
                        raise RuntimeError("No PFX available to sign the transaction")
                    tx = sign_payload(tx, pkey, cert)
                    print(f"✔ Signed transaction {file}")

                # Save signed JSON
                signed_path = os.path.join(signed_folder, file)
                with open(signed_path, "w", encoding="utf-8") as f:
                    json.dump(tx, f, indent=2)

                # Prepare MT199
                mt199_text = prepare_mt199(tx)
                mt199_file = os.path.join(
                    mt199_output, file.replace(".json", ".mt199.txt")
                )
                with open(mt199_file, "w", encoding="utf-8") as f:
                    f.write(mt199_text)
                print(f"✔ MT199 prepared: {mt199_file}")

                # Send MT199 to HSBC (unless dry run)
                tx_id = tx.get("transaction", {}).get("koreId") or file
                if dry_run:
                    msg = "Dry run: not sent"
                    print(f"(dry) Would send MT199 for {tx_id} to {swift_api_url}")
                    log_transaction(tx_id, "DryRun", msg)
                else:
                    success, response_msg = send_mt199(
                        mt199_text, tx_id, client_cert=client_cert
                    )
                    log_transaction(
                        tx_id, "Success" if success else "Failure", response_msg
                    )

            except Exception as e:
                err = f"Processing failed for {file}: {e}\n{traceback.format_exc()}"
                print(f"❌ {err}")
                log_transaction(file, "Failure", err)
    finally:
        SWIFT_API_URL = old_url


def _parse_args():
    p = argparse.ArgumentParser(
        description="Prepare, sign and (optionally) send MT199 messages from JSON transactions"
    )
    p.add_argument(
        "--pfx",
        default=PFX_PATH,
        help="Path to PFX/PKCS12 file (or set PFX_PATH env var)",
    )
    p.add_argument(
        "--pfx-password",
        default=PFX_PASSWORD,
        help="PFX password (or set PFX_PASSWORD env var)",
    )
    p.add_argument(
        "--tx-folder",
        default=TX_FOLDER,
        help="Folder containing transaction JSON files",
    )
    p.add_argument(
        "--signed-folder",
        default=SIGNED_FOLDER,
        help="Folder to write signed JSON files",
    )
    p.add_argument(
        "--mt199-output", default=MT199_OUTPUT, help="Folder to write MT199 text files"
    )
    p.add_argument(
        "--swift-api-url",
        default=SWIFT_API_URL,
        help="SWIFT API URL to send MT199 payloads",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Prepare files but do not send to the SWIFT API",
    )
    # KeyVault options
    p.add_argument(
        "--keyvault-name", help="Azure Key Vault name (short name, not full URL)"
    )
    p.add_argument(
        "--pfx-secret-name",
        help="Name of Key Vault secret that holds the base64-encoded PFX bytes",
    )
    p.add_argument(
        "--pfx-password-secret",
        help="Name of Key Vault secret that holds the PFX password",
    )
    p.add_argument(
        "--use-client-cert",
        action="store_true",
        help="Extract client cert/key from PFX and use TLS client auth for requests",
    )
    args = p.parse_args()
    if args.pfx_password is None and not (
        args.keyvault_name and args.pfx_password_secret
    ):
        p.error(
            "PFX_PASSWORD, --pfx-password, or a Key Vault password secret is required"
        )
    return args


if __name__ == "__main__":
    args = _parse_args()

    # ensure folders exist according to passed args
    os.makedirs(args.signed_folder, exist_ok=True)
    os.makedirs(args.mt199_output, exist_ok=True)
    os.makedirs(LOG_FOLDER, exist_ok=True)

    # Determine PFX source: file or Key Vault
    temp_files = []
    pfx_path = args.pfx
    pfx_password = args.pfx_password
    client_cert = None

    try:
        if args.keyvault_name and (args.pfx_secret_name or args.pfx_password_secret):
            if not AZURE_AVAILABLE:
                raise RuntimeError(
                    "Azure SDK not available. Install azure-identity and azure-keyvault-secrets to use Key Vault features."
                )

            # Fetch PFX bytes if requested
            if args.pfx_secret_name:
                secret_val = get_secret_from_keyvault(
                    args.keyvault_name, args.pfx_secret_name
                )
                # secret expected as base64-encoded PFX
                pfx_bytes = base64.b64decode(secret_val)
                # write to temp file and point pfx_path to it
                tf = tempfile.NamedTemporaryFile(delete=False, suffix=".pfx")
                tf.write(pfx_bytes)
                tf.flush()
                tf.close()
                pfx_path = tf.name
                temp_files.append(tf.name)

            # Fetch pfx password if requested
            if args.pfx_password_secret:
                pfx_password = get_secret_from_keyvault(
                    args.keyvault_name, args.pfx_password_secret
                )

        # If client cert use requested, extract PFX to PEMs
        if args.use_client_cert:
            if not pfx_path or pfx_password is None:
                raise RuntimeError(
                    "PFX path and password required to extract client cert"
                )
            cert_pem, key_pem = extract_pfx_to_pems_from_file(pfx_path, pfx_password)
            client_cert = (cert_pem, key_pem)
            temp_files.extend([cert_pem, key_pem])

        # Run the processing
        process_transactions(
            pfx_path=pfx_path,
            pfx_password=pfx_password,
            tx_folder=args.tx_folder,
            signed_folder=args.signed_folder,
            mt199_output=args.mt199_output,
            swift_api_url=args.swift_api_url,
            dry_run=args.dry_run,
            client_cert=client_cert,
        )

    finally:
        # Cleanup any temporary files we created
        for t in temp_files:
            try:
                os.remove(t)
            except Exception:
                pass

    print("✅ All transactions processed (see logs for details).")
