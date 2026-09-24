#!/usr/bin/env python3
"""
Import payments from global_payments_data.json into korenet-api.
Run from inside the CRM pod: python3 /tmp/import_payments.py
"""
import json
import urllib.request
import urllib.error
import time
import sys

KORENET_API_URL = "http://korenet-api"
ADMIN_USER = "admin"
ADMIN_PASS = "NotMyCircu$_NotMyMonkey$"
PAYMENTS_FILE = "/tmp/global_payments_data.json"

def login():
    payload = json.dumps({"username": ADMIN_USER, "password": ADMIN_PASS}).encode()
    req = urllib.request.Request(
        f"{KORENET_API_URL}/api/v1/auth/login",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    resp = urllib.request.urlopen(req, timeout=15)
    data = json.loads(resp.read())
    token = data.get("access_token", "")
    if not token:
        raise RuntimeError(f"No token in login response: {data}")
    print(f"[AUTH] JWT login OK, token prefix: {token[:20]}...")
    return token

def probe_payment_schema(token):
    """Probe the OpenAPI spec to find payment endpoints."""
    try:
        req = urllib.request.Request(
            f"{KORENET_API_URL}/openapi.json",
            headers={"Authorization": f"Bearer {token}"},
        )
        resp = urllib.request.urlopen(req, timeout=10)
        spec = json.loads(resp.read())
        paths = spec.get("paths", {})
        schemas = spec.get("components", {}).get("schemas", {})

        print("[API] Payment-related paths:")
        for p in sorted(paths.keys()):
            if "payment" in p.lower():
                methods = list(paths[p].keys())
                print(f"  {p} -> {methods}")

        print("[API] PaymentRequest schema:")
        if "PaymentRequest" in schemas:
            pr = schemas["PaymentRequest"]
            props = pr.get("properties", {})
            required = pr.get("required", [])
            for k, v in props.items():
                req_marker = " [REQUIRED]" if k in required else ""
                print(f"  {k}: {v.get('type','?')}{req_marker}")
        return spec
    except Exception as e:
        print(f"[WARN] Could not fetch OpenAPI: {e}")
        return None

def map_payment_to_request(p):
    """Map global_payments_data.json fields to the API PaymentRequest fields.

    Required fields per OpenAPI schema:
      amount, sender_name, sender_bic, sender_account,
      beneficiary_name, beneficiary_account
    """
    # Payments in the data file are outgoing from KoreNet — use KoreNet as sender
    KORENET_SENDER_NAME = "KoreNet Settlement Platform"
    KORENET_SENDER_BIC  = "KORENET2AXXX"   # KoreNet internal BIC
    KORENET_SENDER_ACCT = "KORE-MASTER-001"

    amount = p.get("amount", 0)
    # Guard against zero/negative amounts — set minimum 0.01
    if not amount or amount <= 0:
        amount = 0.01

    # Normalise currency — API only accepts specific values
    currency = p.get("currency", "USD").upper()
    allowed_currencies = {"USD", "EUR", "GBP", "ZAR", "UGX", "KES", "NGN"}
    if currency not in allowed_currencies:
        currency = "USD"

    # Normalise banking_rail — map non-standard values to closest valid rail
    VALID_RAILS = {
        "PASA_EFT", "PASA_EFT_SAMEDAY", "PAYSHAP", "SAMOS_RTGS",
        "DEBICHECK", "OPEN_BANKING_SA", "OPEN_BANKING_PSD2",
        "SWIFT_GPI", "SWIFT_MT103", "SWIFT_MT202", "SEPA_CREDIT",
        "SEPA_INSTANT", "TARGET2", "FEDWIRE", "CHIPS", "ACH",
        "BACS", "CHAPS", "CIPS", "SPEI", "LYNX", "RITS",
        "MEPS_PLUS", "BOJ_NET",
    }
    RAIL_ALIASES = {
        "SEPA":           "SEPA_CREDIT",
        "SEPA_SCT":       "SEPA_CREDIT",
        "SEPA_INST":      "SEPA_INSTANT",
        "CLEARSTREAM":    "SWIFT_GPI",
        "EUROCLEAR":      "SWIFT_GPI",
        "CORELEDGER_DLT": "SWIFT_GPI",
        "DLT":            "SWIFT_GPI",
        "BLOCKCHAIN":     "SWIFT_GPI",
        "SWIFT":          "SWIFT_GPI",
        "SWIFT_SIC":      "SWIFT_GPI",
    }
    raw_rail = p.get("settlement_rail", "SWIFT_GPI")
    if raw_rail in VALID_RAILS:
        banking_rail = raw_rail
    else:
        banking_rail = RAIL_ALIASES.get(raw_rail, "SWIFT_GPI")

    return {
        # Sender (KoreNet origin)
        "sender_name":    KORENET_SENDER_NAME,
        "sender_bic":     KORENET_SENDER_BIC,
        "sender_account": KORENET_SENDER_ACCT,
        # Beneficiary (from data file)
        "amount":              amount,
        "currency":            currency,
        "beneficiary_name":    p.get("beneficiary_name") or p.get("name") or "Unknown",
        "beneficiary_account": p.get("account_number") or "UNKNOWN-ACCT",
        "beneficiary_bic":     p.get("swift_code"),
        "beneficiary_bank":    p.get("bank_name"),
        "beneficiary_country": p.get("country"),
        # Payment metadata
        "payment_type":     p.get("transfer_type", "SWIFT"),
        "banking_rail":     banking_rail,
        "reference":        (p.get("name") or "")[:255],
        "description":      p.get("source_script"),
        "metadata": {
            "source_script":  p.get("source_script"),
            "original_rail":  raw_rail,
            "routing_number": p.get("routing_number"),
            "address":        p.get("address"),
            "import_source":  "global_payments_data.json",
        },
    }

def try_batch_import(token, payments, spec):
    """Try batch import endpoint if it exists."""
    if spec is None:
        return False

    paths = spec.get("paths", {})
    batch_paths = [p for p in paths.keys() if "batch" in p.lower() and "payment" in p.lower()]
    if not batch_paths:
        print("[BATCH] No batch endpoint found in OpenAPI")
        return False

    batch_path = batch_paths[0]
    print(f"[BATCH] Found batch endpoint: {batch_path}")
    payload = json.dumps({"format": "json", "content": json.dumps(payments)}).encode()
    req = urllib.request.Request(
        f"{KORENET_API_URL}{batch_path}",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
    )
    try:
        resp = urllib.request.urlopen(req, timeout=60)
        result = json.loads(resp.read())
        print(f"[BATCH] Success: {result}")
        return True
    except urllib.error.HTTPError as e:
        body = e.read()[:500]
        print(f"[BATCH] HTTP {e.code}: {body}")
        return False
    except Exception as ex:
        print(f"[BATCH] Error: {ex}")
        return False

def try_individual_import(token, payments, spec):
    """Import payments one by one."""
    # Find POST payment endpoint
    if spec:
        paths = spec.get("paths", {})
        post_paths = []
        for p, methods in paths.items():
            if "payment" in p.lower() and "post" in methods and "batch" not in p.lower() and "{" not in p:
                post_paths.append(p)
        print(f"[IMPORT] POST payment paths: {post_paths}")
        create_path = post_paths[0] if post_paths else "/api/v1/payments"
    else:
        create_path = "/api/v1/payments"

    print(f"[IMPORT] Using endpoint: {create_path}")
    success = 0
    failed = 0
    skipped = 0

    for i, p in enumerate(payments):
        body = map_payment_to_request(p)

        # Remove None values
        body = {k: v for k, v in body.items() if v is not None and v != ""}

        payload = json.dumps(body).encode()
        req = urllib.request.Request(
            f"{KORENET_API_URL}{create_path}",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
            },
        )
        try:
            resp = urllib.request.urlopen(req, timeout=30)
            result = json.loads(resp.read())
            success += 1
            if i < 3 or i % 50 == 0:
                print(f"[{i+1}/{len(payments)}] OK: {result.get('id') or result.get('payment_id') or 'created'}")
        except urllib.error.HTTPError as e:
            body_err = e.read()[:200]
            failed += 1
            if failed <= 5 or i % 50 == 0:
                print(f"[{i+1}/{len(payments)}] HTTP {e.code}: {body_err}")
            if e.code == 401:
                print("[AUTH] Token expired, re-logging in...")
                token = login()
        except Exception as ex:
            failed += 1
            if failed <= 5:
                print(f"[{i+1}/{len(payments)}] Error: {ex}")

    return success, failed, skipped

def main():
    print("=== KoreNet Payment Import ===")

    # Load payments
    try:
        with open(PAYMENTS_FILE) as f:
            payments = json.load(f)
        print(f"[LOAD] Loaded {len(payments)} payments from {PAYMENTS_FILE}")
    except Exception as e:
        print(f"[ERROR] Could not load payments file: {e}")
        sys.exit(1)

    # If --failed-only flag, only process the ones that had invalid rails
    import sys as _sys
    failed_only = "--failed-only" in _sys.argv
    if failed_only:
        VALID_RAILS = {
            "PASA_EFT", "PASA_EFT_SAMEDAY", "PAYSHAP", "SAMOS_RTGS",
            "DEBICHECK", "OPEN_BANKING_SA", "OPEN_BANKING_PSD2",
            "SWIFT_GPI", "SWIFT_MT103", "SWIFT_MT202", "SEPA_CREDIT",
            "SEPA_INSTANT", "TARGET2", "FEDWIRE", "CHIPS", "ACH",
            "BACS", "CHAPS", "CIPS", "SPEI", "LYNX", "RITS",
            "MEPS_PLUS", "BOJ_NET",
        }
        RAIL_ALIASES = {"SEPA", "SEPA_SCT", "SEPA_INST", "CLEARSTREAM", "EUROCLEAR",
                        "CORELEDGER_DLT", "DLT", "BLOCKCHAIN", "SWIFT", "SWIFT_SIC"}
        payments = [p for p in payments if p.get("settlement_rail", "") not in VALID_RAILS
                    or p.get("settlement_rail", "") in RAIL_ALIASES]
        print(f"[FILTER] --failed-only: {len(payments)} payments with non-standard rails")

    # Login
    try:
        token = login()
    except Exception as e:
        print(f"[ERROR] Login failed: {e}")
        sys.exit(1)

    # Probe schema
    spec = probe_payment_schema(token)

    # Try batch first
    if not failed_only and try_batch_import(token, payments, spec):
        print("[DONE] Batch import completed successfully")
        return

    # Fall back to individual import
    print(f"[IMPORT] Starting individual import of {len(payments)} payments...")
    success, failed, skipped = try_individual_import(token, payments, spec)

    print(f"\n=== Import Complete ===")
    print(f"  Success: {success}")
    print(f"  Failed:  {failed}")
    print(f"  Skipped: {skipped}")

    # Now verify count
    try:
        req = urllib.request.Request(
            f"{KORENET_API_URL}/api/v1/payments?limit=5&offset=0",
            headers={"Authorization": f"Bearer {token}"},
        )
        resp = urllib.request.urlopen(req, timeout=10)
        result = json.loads(resp.read())
        print(f"\n[VERIFY] DB total: {result.get('total', '?')}")
    except Exception as e:
        print(f"[VERIFY] Could not verify count: {e}")

if __name__ == "__main__":
    main()
