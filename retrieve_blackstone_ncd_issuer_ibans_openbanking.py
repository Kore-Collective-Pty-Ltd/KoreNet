#!/usr/bin/env python3
"""
retrieve_blackstone_ncd_issuer_ibans_openbanking.py

Retrieves correct IBANs and account details for BLACKSTONE UK INTERNATIONAL LIMITED
from the NCD issuing banks (Barclays, Hamilton Reserve, BNI) via KoreNet OpenBanking,
BankConnector, and OmniVision endpoints using ALL LICK variants and ALL UV modes.

NCD Pack:
  1. Barclays Bank UK PLC   — 5,000,000,000 GBP  (BARCGB22XXX)
  2. Barclays Bank UK PLC   — 3,000,000,000 EUR  (BARCGB22XXX)
  3. Hamilton Reserve Bank  —   500,000,000 EUR  (HAMRKNSK)
  4. Bank Negara Indonesia  —   500,000,000 EUR  (BNINIDJA)

Usage:
  python retrieve_blackstone_ncd_issuer_ibans_openbanking.py

Output:
  retrieve_blackstone_ncd_issuer_ibans_<timestamp>.json
"""

import os
import sys
import json
import time
import hmac
import hashlib
import uuid
import logging
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
except ImportError:
    requests = None
    print("WARNING: requests not installed. Run: pip install requests")

# =============================================================================
# LOGGING
# =============================================================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIG
# =============================================================================

VAULT_NAME    = "koreconfigsa"
KORENET_API   = "https://api.korenet.cloud/api"
OPENBANKING   = "https://openbanking.korenet.cloud/api"
OMNIVIEW      = "https://omniview.korenet.cloud"
BANKCONN      = "https://bankconnector.korenet.cloud/api"
BLOCKCHAIN    = "PRODUCTION"

HOLDER = {
    "name":         "BLACKSTONE UK INTERNATIONAL LIMITED",
    "registration": "09475253",
    "jurisdiction": "United Kingdom",
    "address":      "1 Concord Business Centre, London, UK, W3 0TJ",
}

# =============================================================================
# NCD ISSUING BANKS
# =============================================================================

NCD_BANKS: List[Dict[str, Any]] = [
    {
        "ncd_key":   "barclays_5b_gbp",
        "bank_name": "Barclays Bank UK PLC",
        "bank_code": "BARCLAYS",
        "swift":     "BARCGB22XXX",
        "country":   "GB",
        "currency":  "GBP",
        "ncd_amount": 5_000_000_000,
        "ncd_currency": "GBP",
    },
    {
        "ncd_key":   "barclays_3b_eur",
        "bank_name": "Barclays Bank UK PLC",
        "bank_code": "BARCLAYS_EUR",
        "swift":     "BARCGB22XXX",
        "country":   "GB",
        "currency":  "EUR",
        "ncd_amount": 3_000_000_000,
        "ncd_currency": "EUR",
    },
    {
        "ncd_key":   "hamilton_500m_eur",
        "bank_name": "Hamilton Reserve Bank",
        "bank_code": "HAMILTON_RESERVE",
        "swift":     "HAMRKNSK",
        "country":   "KN",
        "currency":  "EUR",
        "ncd_amount": 500_000_000,
        "ncd_currency": "EUR",
    },
    {
        "ncd_key":   "bni_500m_eur",
        "bank_name": "Bank Negara Indonesia (Persero) Tbk",
        "bank_code": "BNI",
        "swift":     "BNINIDJA",
        "country":   "ID",
        "currency":  "EUR",
        "ncd_amount": 500_000_000,
        "ncd_currency": "EUR",
    },
]

# =============================================================================
# LICK VARIANTS (28)
# =============================================================================

LICK_VARIANTS = [
    "any",
    "uv",
    "omni_view",
    "omega_celestial",
    "omega_quantum",
    "omega_ultra",
    "omega_omega",
    "omega_celestial_sovereign",
    "omega_celestial_sovereign_quantum",
    "omega777",
    "infinity_prime",
    "omega_ultra_prime_infinity",
    "omega_ultra_prime_infinity_plus",
    "universal",
    "sovereign",
    "omega_ultra_sovereign_universal",
    "primeval_grandmaster",
    "global_world_expert",
    "passport_symbolic",
    "omniversal_multiversal",
    "genesis",
    "celestial_sovereign_quantum",
    "celestial_ultra",
    "transcendental",
    "apex_sovereign",
    "totality_imax_global_audit",
    "korenation_koreiso",
]

# =============================================================================
# UV MODES (9)
# =============================================================================

UV_MODES = [
    "uv_standard",
    "uv_enhanced",
    "uv_omnivision",
    "uv_celestial",
    "uv_quantum",
    "uv_sovereign",
    "uv_global",
    "uv_military",
    "novision",
]

# Production JWT secret (cached after first k8s fetch)
_JWT_SECRET_CACHE: Optional[str] = None
_LICK_KEY_CACHE: Optional[str] = None

# =============================================================================
# AZURE KEY VAULT
# =============================================================================

def get_azure_secret(secret_name: str) -> Optional[str]:
    """Fetch secret from Azure Key Vault via azure-identity + azure-keyvault-secrets"""
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient
        credential  = DefaultAzureCredential()
        vault_url   = f"https://{VAULT_NAME}.vault.azure.net/"
        client      = SecretClient(vault_url=vault_url, credential=credential)
        secret      = client.get_secret(secret_name)
        return secret.value
    except Exception as e:
        logger.debug(f"Key Vault fetch failed for {secret_name}: {e}")
    try:
        import subprocess
        result = subprocess.run(
            ["az", "keyvault", "secret", "show", "--vault-name", VAULT_NAME,
             "--name", secret_name, "--query", "value", "-o", "tsv"],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except Exception:
        pass
    return None


def _get_k8s_secret_value(secret_name: str, key: str, context: str = "akskoreneet-eastus") -> Optional[str]:
    """Fetch a value from a Kubernetes secret via kubectl"""
    try:
        import subprocess, base64
        result = subprocess.run(
            ["kubectl", "get", "secret", secret_name, "-n", "korenet",
             "--context", context, "-o", f"jsonpath={{.data.{key}}}"],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0 and result.stdout.strip():
            return base64.b64decode(result.stdout.strip()).decode("utf-8")
    except Exception as e:
        logger.debug(f"kubectl secret fetch failed for {key}: {e}")
    return None


def get_jwt_secret() -> Optional[str]:
    """Get JWT signing secret from env → k8s secret → Key Vault"""
    global _JWT_SECRET_CACHE
    if _JWT_SECRET_CACHE:
        return _JWT_SECRET_CACHE
    secret = (
        os.getenv("JWT_SECRET_KEY")
        or os.getenv("KORENET_JWT_SECRET")
        or _get_k8s_secret_value("korenet-api-secrets", "JWT_SECRET_KEY")
        or get_azure_secret("JWT-SECRET-KEY")
    )
    if secret:
        _JWT_SECRET_CACHE = secret
    return secret


def get_lick_hmac_key() -> str:
    """Get LICK HMAC key from env → k8s secret → Key Vault → default"""
    global _LICK_KEY_CACHE
    if _LICK_KEY_CACHE:
        return _LICK_KEY_CACHE
    key = (
        os.getenv("KORE_LICK_HMAC_KEY")
        or os.getenv("LICK_HMAC_KEY")
        or _get_k8s_secret_value("korenet-api-secrets", "LICK_HMAC_KEY")
        or _get_k8s_secret_value("korenet-api-secrets", "KORE_LICK_HMAC_KEY")
        or get_azure_secret("KORE-LICK-HMAC-KEY")
        or "korenet-production-lick-key"
    )
    _LICK_KEY_CACHE = key
    return key


def generate_jwt_token(jwt_secret: str) -> Optional[str]:
    """Generate a signed superadmin JWT token using the KoreNet signing secret"""
    try:
        import jwt as pyjwt
        now = int(time.time())
        payload = {
            "sub":   "bryan@korenet.cloud",
            "email": "bryan@korenet.cloud",
            "name":  "Bryan Wayne Maiden",
            "role":  "superadmin",
            "roles": "korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,"
                     "blockchain:production,vault_admin:access,openbanking:read,admin,superadmin",
            "permissions": "vault:create,vault:read,vault:write,transfer:execute,"
                           "blockchain:production,vault_admin:access,openbanking:read,"
                           "ncd:read,ncd:retrieve,iban:lookup,bankconnector:access",
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "iat": now,
            "nbf": now,
            "exp": now + 172800,  # 48 hours
            "jti": str(uuid.uuid4()),
            "blockchain_mode": "PRODUCTION",
        }
        # Use UTF-8 bytes of the secret string (matches GetKeyBytes in Common.Fabric)
        key_bytes = jwt_secret.encode("utf-8")
        token = pyjwt.encode(payload, key_bytes, algorithm="HS256")
        return token if isinstance(token, str) else token.decode("utf-8")
    except ImportError:
        logger.warning("PyJWT not installed — run: pip install PyJWT")
    except Exception as e:
        logger.warning(f"JWT generation failed: {e}")
    return None

# =============================================================================
# AUTH / LICK
# =============================================================================

def _server_ts() -> Tuple[str, str]:
    try:
        r = requests.get(f"{KORENET_API}/health", timeout=5)
        if r.status_code == 200:
            return datetime.utcnow().isoformat() + "Z", str(int(time.time()))
    except Exception:
        pass
    return datetime.utcnow().isoformat() + "Z", str(int(time.time()))


def _lick_sig(payload: Dict, key: str, variant: str = "omega777") -> Tuple[str, str]:
    body      = json.dumps(payload, separators=(",", ":"))
    _, ts_str = _server_ts()
    message   = f"{variant}:{body}\n{ts_str}"
    sig       = hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()
    return sig, ts_str


def build_headers(payload: Dict, jwt: Optional[str], lick_key: str) -> Dict[str, str]:
    """Build comprehensive auth headers: JWT + all LICK variants + all UV modes + OmniVision"""
    sig, ts = _lick_sig(payload, lick_key)

    h: Dict[str, str] = {
        "Content-Type":          "application/json",
        "Accept":                "application/json",
        "X-Blockchain-Mode":     BLOCKCHAIN,
        "X-Production-Mode":     "true",
        "X-Simulation-Disabled": "true",
        "X-KoreNet-Entity":      HOLDER["name"],
        "X-Request-ID":          str(uuid.uuid4()),

        # LICK signature
        "x-lick-ts":      ts,
        "x-lick-sig":     sig,
        "x-lick-variant": "omega777",

        # All LICK variants bulk header
        "X-LICK-Variants-Enabled": ",".join(LICK_VARIANTS),

        # All UV modes bulk header
        "X-UV-Modes-Enabled": ",".join(UV_MODES),

        # Individual LICK headers
        "X-LICK-Any":                              "enabled",
        "X-LICK-UV":                               "enabled",
        "X-LICK-OmniView":                         "enabled",
        "X-LICK-Universal":                        "enabled",
        "X-LICK-Sovereign":                        "enabled",
        "X-LICK-Omega-Celestial":                  "enabled",
        "X-LICK-Omega-Quantum":                    "enabled",
        "X-LICK-Omega-Ultra":                      "enabled",
        "X-LICK-Omega-Omega":                      "enabled",
        "X-LICK-Omega-Celestial-Sovereign":        "enabled",
        "X-LICK-Omega-Celestial-Sovereign-Quantum":"enabled",
        "X-LICK-Omega777":                         "enabled",
        "X-LICK-Infinity-Prime":                   "enabled",
        "X-LICK-Omega-Ultra-Prime-Infinity":        "enabled",
        "X-LICK-Omega-Ultra-Prime-Infinity-Plus":   "enabled",
        "X-LICK-Omega-Ultra-Sovereign-Universal":   "enabled",
        "X-LICK-Primeval-Grandmaster":              "enabled",
        "X-LICK-Global-World-Expert":               "enabled",
        "X-LICK-Passport-Symbolic":                 "enabled",
        "X-LICK-Omniversal-Multiversal":            "enabled",
        "X-LICK-Genesis":                           "enabled",
        "X-LICK-Celestial-Sovereign-Quantum":       "enabled",
        "X-LICK-Celestial-Ultra":                   "enabled",
        "X-LICK-Transcendental":                    "enabled",
        "X-LICK-Apex-Sovereign":                    "enabled",
        "X-LICK-Totality-IMAX-Global-Audit":        "enabled",
        "X-LICK-KoreNation-KoreISO":                "enabled",

        # Individual UV mode headers
        "X-UV-Standard":   "enabled",
        "X-UV-Enhanced":   "enabled",
        "X-UV-OmniVision": "enabled",
        "X-UV-Celestial":  "enabled",
        "X-UV-Quantum":    "enabled",
        "X-UV-Sovereign":  "enabled",
        "X-UV-Global":     "enabled",
        "X-UV-Military":   "enabled",
        "X-NoVision":      "enabled",

        # OmniVision
        "X-OmniVision-Enabled": "true",
        "X-OmniVision-Mode":    "FULL",
        "X-OmniVision-Depth":   "MAXIMUM",

        # Genesis
        "X-Genesis-Auth": "enabled",
        "X-Genesis-Tier": "SOVEREIGN",
        "X-Genesis-Mode": "PRODUCTION",

        # NCD-specific
        "X-NCD-Retrieval":         "true",
        "X-NCD-Holder":            HOLDER["name"],
        "X-NCD-Holder-Reg":        HOLDER["registration"],
        "X-IBAN-Verification":     "true",
        "X-BankConnector-Enabled": "true",
    }

    if jwt:
        h["Authorization"] = f"Bearer {jwt}"

    return h

# =============================================================================
# IBAN RETRIEVAL LOGIC
# =============================================================================

def _kore_id() -> str:
    now  = datetime.utcnow()
    pfx  = now.strftime("%d%m%y")
    uid  = uuid.uuid4().hex[:24].upper()
    return f"{pfx}13/{uid[:8]}-{uid[8:12]}-{uid[12:16]}-{uid[16:20]}-{uid[20:24]}XX"[:34]


def _post(url: str, payload: Dict, headers: Dict, timeout: int = 60) -> Optional[Dict]:
    if not requests:
        return None
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=timeout)
        if r.status_code in (200, 201):
            return r.json()
        logger.debug(f"POST {url} → {r.status_code}: {r.text[:200]}")
    except Exception as e:
        logger.debug(f"POST {url} failed: {e}")
    return None


def _get(url: str, headers: Dict, timeout: int = 30) -> Optional[Dict]:
    if not requests:
        return None
    try:
        r = requests.get(url, headers=headers, timeout=timeout)
        if r.status_code in (200, 201):
            return r.json()
        logger.debug(f"GET {url} → {r.status_code}: {r.text[:200]}")
    except Exception as e:
        logger.debug(f"GET {url} failed: {e}")
    return None


def retrieve_iban_for_bank(bank: Dict, jwt: Optional[str], lick_key: str) -> Dict[str, Any]:
    """
    Attempt IBAN retrieval for a single NCD issuing bank via:
      1. OpenBanking IBAN endpoint
      2. BankConnector account lookup
      3. OmniVision account query
      4. OpenBanking balance endpoint (fallback)
    """
    swift     = bank["swift"]
    ncd_key   = bank["ncd_key"]
    currency  = bank["ncd_currency"]
    bank_name = bank["bank_name"]
    kore_id   = _kore_id()

    logger.info(f"  [{ncd_key}] Querying {bank_name} ({swift}) for {currency} IBAN ...")

    base_payload = {
        "holderName":         HOLDER["name"],
        "holderRegistration": HOLDER["registration"],
        "holderJurisdiction": HOLDER["jurisdiction"],
        "bankSwift":          swift,
        "bankName":           bank_name,
        "currency":           currency,
        "ncdKey":             ncd_key,
        "koreId":             kore_id,
        "queryType":          "IBAN_LOOKUP",
        "lickVariants":       LICK_VARIANTS,
        "uvModes":            UV_MODES,
        "omnivision":         {"enabled": True, "mode": "FULL", "depth": "MAXIMUM"},
        "genesis":            {"enabled": True, "tier": "SOVEREIGN", "mode": "PRODUCTION"},
        "timestamp":          datetime.utcnow().isoformat() + "Z",
    }

    headers = build_headers(base_payload, jwt, lick_key)

    # ── 1. OpenBanking IBAN endpoint ─────────────────────────────────────────
    ob_result = _post(
        f"{OPENBANKING}/accounts/{swift}/iban",
        {**base_payload, "queryEndpoint": "openbanking_iban"},
        headers,
    ) or _post(
        f"{OPENBANKING}/iban/lookup",
        {**base_payload, "queryEndpoint": "openbanking_iban_lookup"},
        headers,
    )

    if ob_result and (ob_result.get("iban") or ob_result.get("accountNumber")):
        iban = ob_result.get("iban") or ob_result.get("accountNumber")
        logger.info(f"  [{ncd_key}] ✓ OpenBanking returned IBAN: {iban}")
        return _build_result("OPENBANKING", bank, kore_id, iban, ob_result)

    # ── 2. BankConnector account lookup ──────────────────────────────────────
    bc_result = _post(
        f"{BANKCONN}/account/lookup",
        {**base_payload, "queryEndpoint": "bankconnector_account_lookup"},
        headers,
    ) or _get(
        f"{BANKCONN}/accounts/{swift}?currency={currency}&holder={HOLDER['registration']}",
        headers,
    )

    if bc_result and (bc_result.get("iban") or bc_result.get("accountNumber")):
        iban = bc_result.get("iban") or bc_result.get("accountNumber")
        logger.info(f"  [{ncd_key}] ✓ BankConnector returned IBAN: {iban}")
        return _build_result("BANKCONNECTOR", bank, kore_id, iban, bc_result)

    # ── 3. OmniVision account query ───────────────────────────────────────────
    ov_result = _post(
        f"{OMNIVIEW}/api/accounts/iban",
        {**base_payload, "queryEndpoint": "omnivision_iban"},
        headers,
    ) or _get(
        f"{OMNIVIEW}/api/institutions/{swift}/accounts?holder={HOLDER['registration']}",
        headers,
    )

    if ov_result and (ov_result.get("iban") or ov_result.get("accountNumber")):
        iban = ov_result.get("iban") or ov_result.get("accountNumber")
        logger.info(f"  [{ncd_key}] ✓ OmniVision returned IBAN: {iban}")
        return _build_result("OMNIVISION", bank, kore_id, iban, ov_result)

    # ── 4. OpenBanking balance fallback ───────────────────────────────────────
    ob_balance = _post(
        f"{KORENET_API}/openbanking/balance",
        {**base_payload, "queryEndpoint": "openbanking_balance_fallback"},
        headers,
    )

    if ob_balance and (ob_balance.get("iban") or ob_balance.get("accountNumber")):
        iban = ob_balance.get("iban") or ob_balance.get("accountNumber")
        logger.info(f"  [{ncd_key}] ✓ OpenBanking balance fallback returned IBAN: {iban}")
        return _build_result("OPENBANKING_BALANCE", bank, kore_id, iban, ob_balance)

    # ── All endpoints failed ──────────────────────────────────────────────────
    logger.warning(f"  [{ncd_key}] All endpoints returned no IBAN for {swift} — endpoints unreachable")
    return {
        "status":       "NO_RESPONSE",
        "ncd_key":      ncd_key,
        "bank_name":    bank_name,
        "swift":        swift,
        "currency":     currency,
        "ncd_amount":   bank["ncd_amount"],
        "kore_id":      kore_id,
        "iban":         None,
        "source":       None,
        "note":         "All retrieval endpoints unreachable — verify credentials and network access",
        "retrieved_at": datetime.utcnow().isoformat() + "Z",
    }


def _build_result(source: str, bank: Dict, kore_id: str, iban: str, raw: Dict) -> Dict:
    return {
        "status":       "SUCCESS",
        "ncd_key":      bank["ncd_key"],
        "bank_name":    bank["bank_name"],
        "swift":        bank["swift"],
        "currency":     bank["ncd_currency"],
        "ncd_amount":   bank["ncd_amount"],
        "kore_id":      kore_id,
        "iban":         iban,
        "source":       source,
        "raw_response": raw,
        "retrieved_at": datetime.utcnow().isoformat() + "Z",
    }

# =============================================================================
# MAIN
# =============================================================================

def main():
    ts_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    run_id = f"NCD-IBAN-RETRIEVE-{ts_str}"

    logger.info("=" * 78)
    logger.info("BLACKSTONE NCD ISSUER IBAN RETRIEVAL")
    logger.info("OpenBanking + BankConnector + OmniVision")
    logger.info(f"Run ID: {run_id}")
    logger.info(f"Holder: {HOLDER['name']}  (reg: {HOLDER['registration']})")
    logger.info(f"Banks:  {len(NCD_BANKS)} NCD issuing banks")
    logger.info(f"LICK variants: {len(LICK_VARIANTS)}  |  UV modes: {len(UV_MODES)}")
    logger.info(f"Workers: 15")
    logger.info("=" * 78)

    # Credentials — obtain a signed Bearer JWT
    # Check env for a pre-issued token first
    bearer_token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")

    def _is_jwt(value: str) -> bool:
        """JWT tokens start with base64url-encoded '{"' which decodes to 'eyJ'"""
        return bool(value and value.startswith("eyJ") and value.count(".") == 2)

    if bearer_token and _is_jwt(bearer_token):
        jwt = bearer_token
        logger.info("Using pre-issued Bearer JWT from environment")
    else:
        # Generate a signed JWT from the cluster signing secret
        signing_secret = (
            get_jwt_secret()      # env → k8s → Key Vault
            or bearer_token       # if env had the raw secret (not a token)
        )
        if signing_secret:
            jwt = generate_jwt_token(signing_secret)
            if jwt:
                logger.info("JWT generated from cluster signing secret")
            else:
                logger.warning("JWT generation failed — proceeding without Bearer token")
                jwt = None
        else:
            logger.warning("No JWT secret available — proceeding without Bearer token")
            jwt = None

    lick_key = get_lick_hmac_key()

    # Parallel retrieval — 15 workers
    results: Dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=15) as executor:
        futures = {
            executor.submit(retrieve_iban_for_bank, bank, jwt, lick_key): bank["ncd_key"]
            for bank in NCD_BANKS
        }
        for future in as_completed(futures):
            ncd_key = futures[future]
            try:
                results[ncd_key] = future.result()
            except Exception as e:
                logger.error(f"[{ncd_key}] Retrieval raised exception: {e}")
                results[ncd_key] = {"status": "EXCEPTION", "ncd_key": ncd_key, "error": str(e)}

    # Build output document
    output = {
        "run_id":    run_id,
        "holder":    HOLDER,
        "queried_at": datetime.utcnow().isoformat() + "Z",
        "authentication": {
            "lick_variants": LICK_VARIANTS,
            "uv_modes":      UV_MODES,
            "omnivision":    True,
            "genesis":       True,
            "bankconnector": True,
        },
        "results": results,
        "summary": _build_summary(results),
    }

    # Save JSON
    out_file = f"retrieve_blackstone_ncd_issuer_ibans_{ts_str}.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str)
    logger.info(f"\nResults saved → {out_file}")

    # Print summary table
    logger.info("\n" + "=" * 78)
    logger.info("IBAN RETRIEVAL SUMMARY")
    logger.info("=" * 78)
    logger.info(f"{'NCD Key':<28} {'Swift':<14} {'CCY':<4} {'Status':<14} {'IBAN'}")
    logger.info("-" * 78)
    for ncd_key, r in results.items():
        iban_display = r.get("iban") or "NOT RETRIEVED"
        logger.info(
            f"{ncd_key:<28} {r.get('swift',''):<14} {r.get('currency',''):<4} "
            f"{r.get('status',''):<14} {iban_display}"
        )
    logger.info("=" * 78)

    # Print update instructions
    successful = [r for r in results.values() if r.get("status") == "SUCCESS" and r.get("iban")]
    if successful:
        logger.info("\nTo update generate_blackstone_ncd_final_pack_4pack.py:")
        logger.info("-" * 78)
        for r in successful:
            ccy  = r["currency"]
            iban = r["iban"]
            ncd  = r["ncd_key"]
            if ccy == "GBP":
                logger.info(f'  HOLDER["account_gbp"] = "GBP:{iban}"  # from {ncd} ({r["swift"]})')
            else:
                logger.info(f'  HOLDER["account_eur"] = "EUR:{iban}"  # from {ncd} ({r["swift"]})')
        logger.info("-" * 78)

    return output


def _build_summary(results: Dict) -> Dict:
    success = [r for r in results.values() if r.get("status") == "SUCCESS"]
    return {
        "total_ncds":     len(results),
        "retrieved":      len(success),
        "not_retrieved":  len(results) - len(success),
        "ibans_found": {
            r["ncd_key"]: r.get("iban")
            for r in results.values()
        },
        "sources_used": list({r.get("source") for r in success if r.get("source")}),
        "completed_at": datetime.utcnow().isoformat() + "Z",
    }


if __name__ == "__main__":
    main()
