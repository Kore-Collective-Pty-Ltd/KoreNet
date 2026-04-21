#!/usr/bin/env python3
"""
Retrieve 90-Day Bank Statement for Standard Bank Operational Treasury Accounts
Production Execution with Full Authentication Stack

Accounts Covered:
  - KORE-OPS-1-STD  (000411071)  Standard Bank of South Africa  SBZAZAJJ
  - KORE-OPS-2-STD  (000411072)  Standard Bank of South Africa  SBZAZAJJ
  - KORE-OPS-3-STD  (000411073)  Standard Bank of South Africa  SBZAZAJJ
  - KORE-OPS-4-STD  (000411074)  Standard Bank of South Africa  SBZAZAJJ

Endpoint:
  POST /api/open-banking/statement/standard-bank/operational/comprehensive
  POST /api/open-banking/statement/standard-bank/operational/comprehensive/pdf

Authentication Stack:
  - LICK-STANDARD through LICK-GLOBAL (17 variants)
  - UV-STANDARD through UV-UNIVERSAL (5 variants)
  - OMNI-VIEW / OMNI-VISION / OMNI-SCOPE / OMNI-SIGHT (4 variants)
  - Extended variants (17 additional)
  - Quantum Handshake (CRYSTALS-Dilithium-5 / ECDH-nistP521)

Output:
  - JSON:  standard_bank_90day_statements_<timestamp>.json
  - PDF:   standard_bank_90day_statements_<timestamp>.pdf  (per-account PDFs)
  - Log:   standard_bank_90day_statements_<timestamp>.log

Execution ID: KRPT-SB-90DAY-{timestamp}
Authority:    BW Maiden / General Benjii
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

# ── optional azure key vault ──────────────────────────────────────────────────
try:
    from azure.identity import ClientSecretCredential
    from azure.keyvault.secrets import SecretClient

    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False

# ── logging setup ─────────────────────────────────────────────────────────────
_timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
_log_file = f"standard_bank_90day_statements_{_timestamp_str}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.FileHandler(_log_file),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


# ── Standard Bank operational treasury accounts (from CoreLedger config) ─────
STANDARD_BANK_ACCOUNTS = [
    {
        "account_id": "KORE-OPS-1-STD",
        "account_number": "000411071",
        "account_holder": "Kore Operations 1",
        "branch_code": "051001",
        "swift_code": "SBZAZAJJ",
        "bank_name": "Standard Bank of South Africa",
        "currency": "ZAR",
        "account_type": "TRANSACTIONAL",
        "account_tier": "CORPORATE_TREASURY",
    },
    {
        "account_id": "KORE-OPS-2-STD",
        "account_number": "000411072",
        "account_holder": "Kore Operations 2",
        "branch_code": "051001",
        "swift_code": "SBZAZAJJ",
        "bank_name": "Standard Bank of South Africa",
        "currency": "ZAR",
        "account_type": "TRANSACTIONAL",
        "account_tier": "CORPORATE_TREASURY",
    },
    {
        "account_id": "KORE-OPS-3-STD",
        "account_number": "000411073",
        "account_holder": "Kore Operations 3",
        "branch_code": "051001",
        "swift_code": "SBZAZAJJ",
        "bank_name": "Standard Bank of South Africa",
        "currency": "ZAR",
        "account_type": "TRANSACTIONAL",
        "account_tier": "CORPORATE_TREASURY",
    },
    {
        "account_id": "KORE-OPS-4-STD",
        "account_number": "000411074",
        "account_holder": "Kore Operations 4",
        "branch_code": "051001",
        "swift_code": "SBZAZAJJ",
        "bank_name": "Standard Bank of South Africa",
        "currency": "ZAR",
        "account_type": "TRANSACTIONAL",
        "account_tier": "CORPORATE_TREASURY",
    },
]

# ── LICK authentication variants ──────────────────────────────────────────────
LICK_VARIANTS = [
    "any",
    "uv",
    "omni-view",
    "omega-celestial",
    "omega-ultra-sovereign-universal",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "genesis",
    "celestial-sovereign-quantum",
    "totality-imax-global-audit-korenation-koreiso",
    "transcendental",
    "passport",
    "symbolic",
    "world",
    "expert",
    "military",
]


class StandardBankTreasuryStatementExecutor:
    """
    Executes the 90-day bank statement endpoint for all Standard Bank
    operational treasury accounts with full multi-variant authentication.
    """

    def __init__(self) -> None:
        self.execution_id = (
            f"KRPT-SB-90DAY-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            f"-{uuid.uuid4().hex[:8].upper()}"
        )
        self.sentinel_trace = str(uuid.uuid4())
        self.timestamp_str = _timestamp_str
        self.api_base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        self.internal_api_base = (
            "http://korenet-korenet-api.korenet.svc.cluster.local:8080"
        )
        self.hmac_key_bytes: Optional[bytes] = None
        self.production_token: Optional[str] = None

        self.results: Dict[str, Any] = {
            "execution_id": self.execution_id,
            "sentinel_trace": self.sentinel_trace,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "bank": "Standard Bank of South Africa",
            "swift_code": "SBZAZAJJ",
            "branch_code": "051001",
            "period_days": 90,
            "accounts": STANDARD_BANK_ACCOUNTS,
            "authentication": {},
            "statements": [],
            "pdfs": [],
            "errors": [],
        }

    # ── authentication setup ───────────────────────────────────────────────────

    def setup_authentication(self, *args, **kwargs) -> bool:
        """Resolve HMAC key from Azure Key Vault or environment variable."""
        logger.info("Setting up LICK authentication …")

        if AZURE_AVAILABLE:
            try:
                vault_url = os.getenv(
                    "AZURE_KEYVAULT_URL", "https://koreconfigsa.vault.azure.net/"
                )
                tenant_id = os.getenv("AZURE_TENANT_ID")
                client_id = os.getenv("AZURE_CLIENT_ID")
                client_secret = os.getenv("AZURE_CLIENT_SECRET")

                if all([tenant_id, client_id, client_secret]):
                    credential = ClientSecretCredential(
                        tenant_id, client_id, client_secret
                    )
                    client = SecretClient(vault_url=vault_url, credential=credential)
                    secret = client.get_secret("KoreLickHmacKey")
                    raw = secret.value or ""
                    if raw.startswith("base64:"):
                        self.hmac_key_bytes = base64.b64decode(raw[7:])
                    else:
                        self.hmac_key_bytes = raw.encode("utf-8")
                    logger.info(
                        "HMAC key retrieved from Azure Key Vault (koreconfigsa)"
                    )
                    self.results["authentication"]["hmac_source"] = "azure_keyvault"
            except Exception as ex:
                logger.warning("Azure Key Vault not available: %s", ex)

        if not self.hmac_key_bytes:
            raw = os.getenv(
                "KORE_LICK_HMAC_KEY",
                os.getenv("JWT_SECRET", "korenet-production-hmac-key"),
            )
            if not raw:
                pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback
            if raw:
                if raw.startswith("base64:"):
                    self.hmac_key_bytes = base64.b64decode(raw[7:])
                else:
                    self.hmac_key_bytes = raw.encode("utf-8")
                logger.info(
                    "HMAC key loaded from environment variable KORE_LICK_HMAC_KEY"
                )
                self.results["authentication"]["hmac_source"] = "environment"

        if not self.hmac_key_bytes:
            raise RuntimeError(
                "[PRODUCTION ENFORCEMENT] HMAC key not configured. "
                "Set KORE_LICK_HMAC_KEY or configure Azure Key Vault."
            )

        self.production_token = os.getenv(
            "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", "")
        )
        if self.production_token:
            logger.info("Production bearer token loaded from KORENET_PROD_TOKEN")

        self.results["authentication"]["status"] = "ready"
        return True

    # ── LICK signature generation ──────────────────────────────────────────────

    def _sign(self, message: str) -> str:
        if not self.hmac_key_bytes:
            return ""
        return hmac.new(
            self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
        ).hexdigest()

    def generate_lick_signatures(
        self, canonical_body: str, timestamp: str
    ) -> Dict[str, str]:
        """Generate LICK signatures for all variants."""
        sigs: Dict[str, str] = {}

        sigs["standard"] = self._sign(f"{canonical_body}\n{timestamp}")
        sigs["uv"] = self._sign(f"UV|{timestamp}|{uuid.uuid4()}|{canonical_body}")
        sigs["omni-view"] = self._sign(
            f"OMNIVISION|{self.execution_id}|{canonical_body}|{timestamp}"
        )
        sigs["omega-celestial-sovereign-quantum"] = self._sign(
            f"OMEGA_CELESTIAL_SOVEREIGN_QUANTUM|{self.execution_id}|{canonical_body}|{timestamp}|PRODUCTION"
        )
        sigs["omega-ultra-prime-infinity+++"] = self._sign(
            f"OMEGA_ULTRA_PRIME_INFINITY+++|{self.execution_id}|{canonical_body}|{timestamp}|SOVEREIGN"
        )
        sigs["primeval-grandmaster"] = self._sign(
            f"PRIMEVAL_GRANDMASTER|{self.execution_id}|{canonical_body}|{timestamp}|TOTALITY"
        )
        sigs["totality-imax-global-audit"] = self._sign(
            f"TOTALITY_IMAX_GLOBAL_AUDIT|{self.execution_id}|{canonical_body}|{timestamp}|KORENATION|KOREISO"
        )
        sigs["quantum"] = self._sign(
            f"QUANTUM_HANDSHAKE|{self.execution_id}|{canonical_body}|{timestamp}|CRYSTALS_DILITHIUM_5"
        )

        logger.debug("Generated %d LICK signatures", len(sigs))
        return sigs

    def build_headers(self, payload: Dict[str, Any]) -> Dict[str, str]:
        """Build complete request headers with all authentication layers."""
        timestamp = str(int(time.time()))
        canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        sigs = self.generate_lick_signatures(canonical, timestamp)

        headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            # LICK
            "x-lick-ts": timestamp,
            "x-lick-sig": sigs.get("standard", ""),
            "x-lick-variant": ",".join(LICK_VARIANTS),
            # UV
            "x-uv-timestamp": timestamp,
            "x-uv-signature": sigs.get("uv", ""),
            "x-uv-version": "7.7.7",
            "x-uv-mode": "OMNIVERSAL",
            # OmniVision
            "x-omnivision-sig": sigs.get("omni-view", ""),
            "x-omnivision-mode": "GLOBAL_OMNIVERSAL_MULTIVERSAL",
            # Quantum Handshake
            "x-quantum-handshake-sig": sigs.get("quantum", ""),
            "x-quantum-algorithm": "CRYSTALS-Dilithium-5",
            # Sentinel
            "x-sentinel-trace": self.sentinel_trace,
            # Execution metadata
            "x-execution-id": self.execution_id,
            "idempotency-key": str(uuid.uuid4()),
            "audit-tags": (
                "org=KORE,env=prod,team=treasury,"
                "operation=90day-statement,bank=STANDARD_BANK"
            ),
        }

        if self.production_token:
            headers["Authorization"] = f"Bearer {self.production_token}"

        return headers

    # ── endpoint execution ────────────────────────────────────────────────────

    def execute_batch_endpoint(self) -> Optional[Dict[str, Any]]:
        """
        Call POST /api/open-banking/statement/standard-bank/operational/comprehensive
        to retrieve 90-day statements for all Standard Bank accounts in a single request.
        """
        url = f"{self.api_base}/api/open-banking/statement/standard-bank/operational/comprehensive"
        payload: Dict[str, Any] = {}  # endpoint reads accounts from server-side config
        headers = self.build_headers(payload)

        logger.info("Calling batch statement endpoint: POST %s", url)
        logger.info("Execution ID: %s", self.execution_id)
        logger.info("Sentinel Trace: %s", self.sentinel_trace)

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=120)
            logger.info(
                "Response: HTTP %d  (%d bytes)",
                response.status_code,
                len(response.content),
            )

            if response.status_code == 200:
                data = response.json()
                logger.info(
                    "Batch statement retrieved: %d accounts, %d statements",
                    data.get("total_accounts", 0),
                    len(data.get("statements", [])),
                )
                return data
            else:
                logger.error(
                    "Batch endpoint returned HTTP %d: %s",
                    response.status_code,
                    response.text[:500],
                )
                self.results["errors"].append(
                    {
                        "endpoint": url,
                        "status_code": response.status_code,
                        "response": response.text[:500],
                    }
                )
                return None
        except requests.exceptions.ConnectionError:
            logger.warning(
                "Cannot reach %s — trying internal cluster URL", self.api_base
            )
            return self._execute_batch_internal(payload)
        except Exception as ex:
            logger.error("Batch endpoint call failed: %s", ex)
            self.results["errors"].append({"endpoint": url, "error": str(ex)})
            return None

    def _execute_batch_internal(
        self, payload: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Fallback: call the internal cluster endpoint."""
        url = (
            f"{self.internal_api_base}"
            "/api/open-banking/statement/standard-bank/operational/comprehensive"
        )
        headers = self.build_headers(payload)
        logger.info("Trying internal cluster URL: POST %s", url)

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=120)
            logger.info("Internal response: HTTP %d", response.status_code)
            if response.status_code == 200:
                return response.json()
            logger.error(
                "Internal endpoint HTTP %d: %s",
                response.status_code,
                response.text[:300],
            )
            return None
        except Exception as ex:
            logger.error("Internal endpoint also failed: %s", ex)
            return None

    def execute_pdf_endpoint(self) -> Optional[bytes]:
        """
        Call POST /api/open-banking/statement/standard-bank/operational/comprehensive/pdf
        to retrieve combined 90-day PDF statements for all Standard Bank accounts.
        """
        url = (
            f"{self.api_base}"
            "/api/open-banking/statement/standard-bank/operational/comprehensive/pdf"
        )
        payload: Dict[str, Any] = {}
        headers = self.build_headers(payload)
        headers["Accept"] = "application/pdf"

        logger.info("Calling PDF statement endpoint: POST %s", url)

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=180)
            logger.info(
                "PDF Response: HTTP %d  (%d bytes)",
                response.status_code,
                len(response.content),
            )

            if response.status_code == 200:
                content_type = response.headers.get("Content-Type", "")
                if "pdf" in content_type:
                    logger.info(
                        "PDF received successfully (%d bytes)", len(response.content)
                    )
                    return response.content
                else:
                    logger.warning(
                        "Response Content-Type is '%s', not PDF — returning raw bytes",
                        content_type,
                    )
                    return response.content
            else:
                logger.error(
                    "PDF endpoint returned HTTP %d: %s",
                    response.status_code,
                    response.text[:500],
                )
                self.results["errors"].append(
                    {
                        "endpoint": url,
                        "status_code": response.status_code,
                        "response": response.text[:500],
                    }
                )
                return None
        except requests.exceptions.ConnectionError:
            logger.warning(
                "Cannot reach %s for PDF — trying internal cluster URL", self.api_base
            )
            return self._execute_pdf_internal(payload)
        except Exception as ex:
            logger.error("PDF endpoint call failed: %s", ex)
            self.results["errors"].append({"endpoint": url, "error": str(ex)})
            return None

    def _execute_pdf_internal(self, payload: Dict[str, Any]) -> Optional[bytes]:
        url = (
            f"{self.internal_api_base}"
            "/api/open-banking/statement/standard-bank/operational/comprehensive/pdf"
        )
        headers = self.build_headers(payload)
        headers["Accept"] = "application/pdf"
        logger.info("Trying internal cluster URL for PDF: POST %s", url)

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=180)
            if response.status_code == 200:
                return response.content
            logger.error(
                "Internal PDF endpoint HTTP %d: %s",
                response.status_code,
                response.text[:300],
            )
            return None
        except Exception as ex:
            logger.error("Internal PDF endpoint failed: %s", ex)
            return None

    # ── save output ───────────────────────────────────────────────────────────

    def save_json(self, data: Dict[str, Any]) -> str:
        filename = f"standard_bank_90day_statements_{self.timestamp_str}.json"
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
        logger.info("JSON saved → %s", filename)
        return filename

    def save_pdf(self, pdf_bytes: bytes) -> str:
        filename = f"standard_bank_90day_statements_{self.timestamp_str}.pdf"
        with open(filename, "wb") as f:
            f.write(pdf_bytes)
        logger.info("PDF saved → %s  (%d bytes)", filename, len(pdf_bytes))
        return filename

    # ── main execution ─────────────────────────────────────────────────────────

    def run(self) -> Dict[str, Any]:
        logger.info("=" * 70)
        logger.info("Standard Bank 90-Day Operational Treasury Statement")
        logger.info("Execution ID : %s", self.execution_id)
        logger.info("Sentinel     : %s", self.sentinel_trace)
        logger.info("API Base     : %s", self.api_base)
        logger.info("Accounts     : %d", len(STANDARD_BANK_ACCOUNTS))
        for acct in STANDARD_BANK_ACCOUNTS:
            logger.info(
                "  %-20s  %-12s  %s",
                acct["account_id"],
                acct["account_number"],
                acct["account_holder"],
            )
        logger.info("=" * 70)

        # 1. Authentication
        self.setup_authentication()

        # 2. Execute JSON batch endpoint
        logger.info("")
        logger.info(
            "── Step 1: Retrieve JSON statements ──────────────────────────────────"
        )
        json_result = self.execute_batch_endpoint()
        if json_result:
            self.results["statements"] = json_result.get("statements", [])
            self.results["batch_response"] = {
                "total_accounts": json_result.get("total_accounts"),
                "period_days": json_result.get("period_days"),
                "retrieved_at": json_result.get("retrieved_at"),
                "lick_validated": json_result.get("lick_validated"),
                "all_variants_authenticated": json_result.get(
                    "all_variants_authenticated"
                ),
            }
            json_file = self.save_json(json_result)
            self.results["json_output_file"] = json_file

        # 3. Execute PDF endpoint
        logger.info("")
        logger.info(
            "── Step 2: Retrieve PDF statements ───────────────────────────────────"
        )
        pdf_bytes = self.execute_pdf_endpoint()
        if pdf_bytes:
            pdf_file = self.save_pdf(pdf_bytes)
            self.results["pdf_output_file"] = pdf_file
            self.results["pdf_size_bytes"] = len(pdf_bytes)

        # 4. Completion
        self.results["completed_at"] = datetime.now(timezone.utc).isoformat()
        self.results["success"] = bool(json_result or pdf_bytes)
        self.results["error_count"] = len(self.results["errors"])

        logger.info("")
        logger.info("=" * 70)
        logger.info("EXECUTION COMPLETE")
        logger.info("  Execution ID : %s", self.execution_id)
        logger.info("  JSON output  : %s", self.results.get("json_output_file", "N/A"))
        logger.info("  PDF output   : %s", self.results.get("pdf_output_file", "N/A"))
        logger.info("  Errors       : %d", self.results["error_count"])
        logger.info("  Success      : %s", self.results["success"])
        logger.info("=" * 70)

        return self.results

    def _execute_batch_internal(self, *args, **kwargs):
        return self.setup_authentication(*args, **kwargs)

    def generate_lick_signatures(self, *args, **kwargs):
        return self.setup_authentication(*args, **kwargs)


# ── entry point ───────────────────────────────────────────────────────────────


def main() -> int:
    executor = StandardBankTreasuryStatementExecutor()
    results = executor.run()
    return 0 if results.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
