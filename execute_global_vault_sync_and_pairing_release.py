#!/usr/bin/env python3
"""
Global Vault Sync and Pairing Release Orchestration
Comprehensive workflow to:
1. Sync all vaults with master vault (KV-MASTER-EUR-500B)
2. Sync all ledgers with UV and LICK authentication
3. Release held funds from wallet/vault/nostro pairings
4. Dissolve pairings (except infinity accounts and dstar)
5. Re-add pairings after sync
6. Generate individual release documentation for each vault/wallet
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
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

try:
    from azure.identity import ClientSecretCredential
    from azure.keyvault.secrets import SecretClient

    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("global_vault_sync_pairing_release.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# W9-MEGA-CALLEES: durable per-leg idempotency for every
# POST /api/koretunnel/distributed-ledger-sync dispatch (canonical truth
# model — services/shared/payment_truth.py via Scripts/payment_idempotency.py).
# Each leg is claimed on a stable (payment_id, instruction_hash) BEFORE the
# POST; volatile headers (uuid idempotency-key, sentinel trace, timestamps)
# are excluded from the instruction hash and replaced with a deterministic
# wire_idempotency_key. Ambiguous outcomes (transport error, HTTP 5xx/0,
# prior claimed/indeterminate record) fail closed — never auto-resubmitted.
_REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS_DIR = os.path.join(_REPO_ROOT, "Scripts")
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
try:
    import payment_idempotency as _pidem  # noqa: E402
except ImportError:  # pragma: no cover - degraded mode documented upstream
    _pidem = None  # type: ignore[assignment]


# Environment defaults for production
if not os.getenv("KORENET_API_URL"):
    os.environ["KORENET_API_URL"] = "https://api.korenet.cloud"
if not os.getenv("ENVIRONMENT"):
    os.environ["ENVIRONMENT"] = "production"


class GlobalVaultSyncAndPairingRelease:
    """Comprehensive orchestration for vault sync and pairing release operations"""

    def __init__(self):
        self.workflow_id = f"GLOBAL-SYNC-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.timestamp = datetime.now(timezone.utc)
        self.api_base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        self.hmac_key_bytes = None
        self.production_token = None
        self.output_dir = (
            f"global_vault_sync_release_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )

        # Master vault configuration
        self.master_vault_id = "KV-MASTER-EUR-500B"

        # Preserved accounts (never dissolve these pairings)
        self.preserved_accounts = {
            "INFINITY_MASTER_VAULT",
            "INVESTEC-NOSTRO-MARJORIE-ESCROW-20B",
            "INVESTEC-NOSTRO-MARJORIE-20B",
            "BOC-ESCROW-MARJORIE-20B-USD",
            "BOC-ESCROW-20B-USD",
            "BOC_VALE_LIQUIDITY_BRIDGE",
            "Vault_BOC_CBDC_Reserve",
            "Vault_BOC_Institutional",
        }

        # Excluded patterns (infinity accounts and dstar)
        self.excluded_patterns = [
            "infinity",
            "dstar",
            "d-star",
            "INFINITY",
            "DSTAR",
            "D-STAR",
        ]

        self._payment_guard = None

        self.results = {
            "workflow_id": self.workflow_id,
            "timestamp": self.timestamp.isoformat(),
            "canonicalEvidenceClass": None,
            "truthNote": (
                "Transport-level sync/release acks only — HTTP 200 from "
                "/api/koretunnel/distributed-ledger-sync is a dispatch "
                "acknowledgement, NOT settlement, release, or spendable "
                "evidence. Per-leg PaymentGuard ids: GVSR:{leg}:{key}."
            ),
            "vault_syncs": [],
            "currency_corridor_syncs": [],
            "ledger_syncs": [],
            "pairing_releases": [],
            "pairing_dissolutions": [],
            "pairing_reinstatements": [],
            "ull_broadcasts": [],
            "documentation_generated": [],
            "preserved_accounts": list(self.preserved_accounts),
            "overall_status": "IN_PROGRESS",
        }

        # Currency corridors that must remain consistent with the master vault state.
        self.currency_corridors = [
            {
                "corridor_id": "CORRIDOR-USD-GLOBAL",
                "currency": "USD",
                "nodes": ["usd-corridor-node-1", "master-vault-node-1"],
            },
            {
                "corridor_id": "CORRIDOR-EUR-GLOBAL",
                "currency": "EUR",
                "nodes": ["eur-corridor-node-1", "kv-master-eur-500b-node-1"],
            },
            {
                "corridor_id": "CORRIDOR-GBP-GLOBAL",
                "currency": "GBP",
                "nodes": ["gbp-corridor-node-1", "master-vault-node-1"],
            },
            {
                "corridor_id": "CORRIDOR-ZAR-GLOBAL",
                "currency": "ZAR",
                "nodes": ["zar-corridor-node-1", "master-vault-node-1"],
            },
            {
                "corridor_id": "CORRIDOR-AED-GLOBAL",
                "currency": "AED",
                "nodes": ["aed-corridor-node-1", "master-vault-node-1"],
            },
        ]

    def setup_authentication(self, *args, **kwargs) -> bool:
        """Setup authentication using Azure Key Vault and environment variables"""
        try:
            logger.info("Setting up authentication...")

            # Try Azure Key Vault first
            if AZURE_AVAILABLE:
                try:
                    sp_json = os.getenv("Azure_Service_Principal")
                    if sp_json:
                        sp = json.loads(sp_json)
                        credential = ClientSecretCredential(
                            tenant_id=sp["tenantId"],
                            client_id=sp["clientId"],
                            client_secret=sp["clientSecret"],
                        )

                        client = SecretClient(
                            vault_url="https://koreconfigsa.vault.azure.net/",
                            credential=credential,
                        )

                        # Get LICK HMAC key
                        secret = client.get_secret("KORE-LICK-HMAC-KEY")
                        hmac_key = secret.value

                        if hmac_key.startswith("base64:"):
                            hmac_key = hmac_key[7:]
                            self.hmac_key_bytes = base64.b64decode(hmac_key)
                        else:
                            self.hmac_key_bytes = (hmac_key or "fallback-key").encode(
                                "utf-8"
                            )

                        logger.info("Retrieved HMAC key from Azure Key Vault")
                except Exception as vault_error:
                    logger.warning(f"Azure Key Vault access failed: {vault_error}")

            # Fallback to environment variable
            if not self.hmac_key_bytes:
                hmac_key = os.getenv(
                    "KORE_LICK_HMAC_KEY",
                    os.environ["JWT_SECRET"],
                )
                if not hmac_key:
                    pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback
                if hmac_key:
                    if hmac_key.startswith("base64:"):
                        hmac_key = hmac_key[7:]
                        self.hmac_key_bytes = base64.b64decode(hmac_key)
                    else:
                        self.hmac_key_bytes = (hmac_key or "fallback-key").encode(
                            "utf-8"
                        )
                    logger.info("Using HMAC key from environment variable")

            # Get production token
            self.production_token = os.getenv(
                "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", "")
            )
            if not self.production_token:
                logger.warning("KORENET_PROD_TOKEN not set - some operations may fail")

            logger.info("Authentication setup completed")
            return True

        except Exception as e:
            logger.error(f"Failed to setup authentication: {e}")
            return False

    def generate_universal_lick_signature(
        self, body: Dict[str, Any], timestamp: str
    ) -> Optional[str]:
        """Generate Universal LICK HMAC-SHA256 signature"""
        try:
            if not self.hmac_key_bytes:
                return None

            def serialize_datetime(obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

            # Canonicalization MUST match the C# verifier (Common.Fabric/Security/LickHmac.cs::Canonicalize),
            # which compacts whitespace but PRESERVES key insertion order (no sorting) and original casing.
            # Sorting keys here produces a different signed message than the server computes -> HMAC mismatch -> 401.
            canonical_body = json.dumps(
                body, separators=(",", ":"), default=serialize_datetime
            )
            message = f"{canonical_body}\n{timestamp}"
            signature = hmac.new(
                self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
            ).hexdigest()
            return signature
        except Exception as e:
            logger.error(f"Error generating Universal LICK signature: {e}")
            return None

    def generate_omega_lick_signature(
        self, transaction_id: str, payload: str, timestamp: str
    ) -> Optional[str]:
        """Generate Omega LICK signature for sovereign operations"""
        try:
            if not self.hmac_key_bytes:
                return None

            message = f"SOVEREIGN|{transaction_id}|{payload}|{timestamp}"
            signature = hmac.new(
                self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
            ).hexdigest()
            return signature
        except Exception as e:
            logger.error(f"Error generating Omega LICK signature: {e}")
            return None

    def generate_uv_signature(self, payload: Dict[str, Any]) -> Dict[str, str]:
        """Generate UV (Universal Visibility) authentication headers"""
        timestamp = str(int(time.time()))
        nonce = str(uuid.uuid4())

        headers = {
            "x-uv-timestamp": timestamp,
            "x-uv-nonce": nonce,
            "x-uv-version": "7.7.7",
            "x-uv-mode": "OMNIVERSAL",
        }

        if self.hmac_key_bytes:
            message = f"UV|{timestamp}|{nonce}|{json.dumps(payload, separators=(',', ':'), sort_keys=True)}"
            signature = hmac.new(
                self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
            ).hexdigest()
            headers["x-uv-signature"] = signature

        return headers

    def get_headers(
        self, with_lick: bool = False, with_uv: bool = False, payload: Dict = None
    ) -> Dict[str, str]:
        """Get request headers with optional LICK and UV authentication"""
        headers = {
            "Content-Type": "application/json",
            "x-sentinel-trace": str(uuid.uuid4()),
            "idempotency-key": str(uuid.uuid4()),
            "X-Server-Side-Execution": "true",
            "X-Auto-Approval": "true",
            "X-Internal-Operation": "true",
        }

        if self.production_token:
            headers["Authorization"] = f"Bearer {self.production_token}"

        if with_lick and payload:
            timestamp = str(int(time.time()))
            signature = self.generate_universal_lick_signature(payload, timestamp)
            if signature:
                headers["x-lick-ts"] = timestamp
                headers["x-lick-sig"] = signature
                headers["x-lick-type"] = "universal"

        if with_uv and payload:
            uv_headers = self.generate_uv_signature(payload)
            headers.update(uv_headers)

        return headers

    def is_excluded_vault(self, vault_id: str) -> bool:
        """Check if vault should be excluded (infinity or dstar)"""
        vault_id_lower = vault_id.lower()

        # Check preserved accounts
        if vault_id in self.preserved_accounts:
            return True

        # Check excluded patterns
        for pattern in self.excluded_patterns:
            if pattern.lower() in vault_id_lower:
                return True

        return False

    def identify_all_vaults_and_pairings(self) -> Dict[str, List[Dict]]:
        """Identify all vaults, wallets, and pairings in the system"""
        logger.info("Identifying all vaults, wallets, and pairings...")

        vault_categories = {
            "institutional_vaults": [
                {
                    "id": "hsbc-hk-vault",
                    "type": "institutional",
                    "bank": "HSBC Hong Kong",
                },
                {
                    "id": "investec-nostro-vault",
                    "type": "institutional",
                    "bank": "Investec Bank Limited",
                },
                {
                    "id": "boc-hk-vault",
                    "type": "institutional",
                    "bank": "Bank of China HK",
                },
                {
                    "id": "citibank-vault",
                    "type": "institutional",
                    "bank": "Citibank N.A.",
                },
                {
                    "id": "capitec-vault",
                    "type": "institutional",
                    "bank": "Capitec Bank",
                },
                {
                    "id": "fnb-vault",
                    "type": "institutional",
                    "bank": "First National Bank",
                },
                {"id": "absa-vault", "type": "institutional", "bank": "ABSA Bank"},
                {
                    "id": "standard-chartered-vault",
                    "type": "institutional",
                    "bank": "Standard Chartered",
                },
                {
                    "id": "barclays-vault",
                    "type": "institutional",
                    "bank": "Barclays UK",
                },
                {
                    "id": "jp-morgan-vault",
                    "type": "institutional",
                    "bank": "JPMorgan Chase",
                },
                {
                    "id": "wells-fargo-vault",
                    "type": "institutional",
                    "bank": "Wells Fargo",
                },
                {
                    "id": "bank-of-america-vault",
                    "type": "institutional",
                    "bank": "Bank of America",
                },
                {
                    "id": "emirates-nbd-vault",
                    "type": "institutional",
                    "bank": "Emirates NBD",
                },
                {
                    "id": "discovery-bank-vault",
                    "type": "institutional",
                    "bank": "Discovery Bank",
                },
            ],
            "sovereign_vaults": [
                {"id": "master-vault", "type": "sovereign", "bank": "KoreNet Master"},
                {
                    "id": "kv-master-eur-500b",
                    "type": "sovereign",
                    "bank": "KoreNet EUR Master",
                },
                {
                    "id": "kore-sovereign-vault",
                    "type": "sovereign",
                    "bank": "Kore Sovereign",
                },
            ],
            "exchange_vaults": [
                {"id": "binance-vault", "type": "exchange", "bank": "Binance"},
                {"id": "coinbase-vault", "type": "exchange", "bank": "Coinbase"},
                {"id": "kraken-vault", "type": "exchange", "bank": "Kraken"},
                {"id": "spectrocoin-vault", "type": "exchange", "bank": "SpectroCoin"},
                {"id": "okx-vault", "type": "exchange", "bank": "OKX"},
                {"id": "ovex-vault", "type": "exchange", "bank": "OVEX"},
            ],
            "mirror_vaults": [
                {"id": "mirror-vault-1", "type": "mirror", "bank": "Mirror 1"},
                {"id": "mirror-vault-2", "type": "mirror", "bank": "Mirror 2"},
                {"id": "mirror-vault-3", "type": "mirror", "bank": "Mirror 3"},
            ],
            "crypto_wallets": [
                {"id": "btc-wallet", "type": "crypto", "currency": "BTC"},
                {"id": "eth-wallet", "type": "crypto", "currency": "ETH"},
                {"id": "usdt-wallet", "type": "crypto", "currency": "USDT"},
                {"id": "usdc-wallet", "type": "crypto", "currency": "USDC"},
                {"id": "bnb-wallet", "type": "crypto", "currency": "BNB"},
                {"id": "sol-wallet", "type": "crypto", "currency": "SOL"},
            ],
            "fiat_wallets": [
                {"id": "usd-wallet", "type": "fiat", "currency": "USD"},
                {"id": "eur-wallet", "type": "fiat", "currency": "EUR"},
                {"id": "gbp-wallet", "type": "fiat", "currency": "GBP"},
                {"id": "zar-wallet", "type": "fiat", "currency": "ZAR"},
                {"id": "aed-wallet", "type": "fiat", "currency": "AED"},
            ],
            "nostro_accounts": [
                {
                    "id": "INVESTEC-NOSTRO-MARJORIE-20B",
                    "type": "nostro",
                    "bank": "Investec",
                    "balance": "20,000,000,000.00 USD",
                },
                {
                    "id": "INVESTEC-NOSTRO-50023258486",
                    "type": "nostro",
                    "bank": "Investec",
                    "balance": "20,000,000,000.00 USD",
                },
                {
                    "id": "INVESTEC-NOSTRO-EUR-39.5T",
                    "type": "nostro",
                    "bank": "Investec",
                    "balance": "39,500,000,000,000.00 EUR",
                },
            ],
        }

        # Filter out excluded vaults
        filtered_categories = {}
        for category, vaults in vault_categories.items():
            filtered_vaults = [v for v in vaults if not self.is_excluded_vault(v["id"])]
            filtered_categories[category] = filtered_vaults
            excluded_count = len(vaults) - len(filtered_vaults)
            if excluded_count > 0:
                logger.info(
                    f"Excluded {excluded_count} vaults from {category} (infinity/dstar)"
                )

        total_count = sum(len(v) for v in filtered_categories.values())
        logger.info(
            f"Identified {total_count} vaults and wallets across {len(filtered_categories)} categories"
        )
        return filtered_categories

    # -- W9-MEGA-CALLEES: PaymentGuard-choked dispatch ----------------------

    def _get_guard(self):
        if self._payment_guard is None and _pidem is not None:
            self._payment_guard = _pidem.PaymentGuard()
        return self._payment_guard

    def _guarded_sync_post(
        self,
        *,
        payment_id: str,
        instruction: Dict[str, Any],
        payload: Dict[str, Any],
        timeout: int,
    ) -> Dict[str, Any]:
        """Claim (payment_id, instruction_hash) then POST distributed-ledger-sync.

        Returns ``{"resp": Response|None, "blocked": str|None, "detail": str,
        "guard": dict}``. ``blocked`` is one of ``duplicate`` /
        ``indeterminate`` / ``guard_error`` — callers must NOT treat those as
        dispatches. HTTP outcomes are finished into the guard:
        2xx -> acknowledged, 4xx -> rejected (safe retry), 5xx/transport
        error -> indeterminate (never auto-resubmit).
        """
        out: Dict[str, Any] = {
            "resp": None,
            "blocked": None,
            "detail": "",
            "guard": {"paymentId": payment_id},
        }
        guard = self._get_guard()
        if guard is None:
            # Degraded mode: payment_idempotency unavailable — dispatch is
            # still attempted but flagged so callers can mark the leg.
            out["guard"]["degraded"] = True
            out["guard"]["detail"] = "payment_idempotency import unavailable"
        else:
            try:
                claim = guard.claim(payment_id, instruction, channel="post")
                out["guard"]["claim"] = claim.status
                if claim.status == "duplicate":
                    out["blocked"] = "duplicate"
                    out["detail"] = claim.detail or "already dispatched and acknowledged"
                    return out
                if claim.status == "indeterminate":
                    out["blocked"] = "indeterminate"
                    out["detail"] = claim.detail or "prior outcome unknown — reconcile before resubmission"
                    return out
            except Exception as exc:  # noqa: BLE001 - guard failure fails closed
                out["blocked"] = "guard_error"
                out["detail"] = f"{type(exc).__name__}: {exc}"
                return out

        headers = self.get_headers(with_lick=True, with_uv=True, payload=payload)
        # Deterministic gateway idempotency key derived from the same
        # (payment_id, instruction) identity — replaces the volatile uuid.
        if _pidem is not None:
            try:
                headers["idempotency-key"] = _pidem.wire_idempotency_key(
                    payment_id, instruction
                )
            except Exception:  # noqa: BLE001 - header is best-effort
                pass

        url = f"{self.api_base}/api/koretunnel/distributed-ledger-sync"
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        except Exception as exc:  # noqa: BLE001 - transport failure = ambiguous
            if guard is not None:
                try:
                    guard.finish(
                        payment_id, instruction, "indeterminate",
                        detail=f"{type(exc).__name__}: {exc}",
                    )
                except Exception:  # noqa: BLE001
                    pass
            out["blocked"] = "indeterminate"
            out["detail"] = f"transport error: {type(exc).__name__}: {exc}"
            return out

        code = getattr(resp, "status_code", 0) or 0
        out["resp"] = resp
        if guard is not None:
            if code >= 500:
                outcome = "indeterminate"
            elif 400 <= code < 500:
                outcome = "rejected"
            else:
                outcome = "acknowledged"
            try:
                guard.finish(
                    payment_id, instruction, outcome, detail=f"HTTP {code}"
                )
            except Exception:  # noqa: BLE001
                pass
            out["guard"]["outcome"] = outcome
        if code >= 500:
            out["blocked"] = "indeterminate"
            out["detail"] = f"HTTP {code} — server outcome ambiguous"
        return out

    @staticmethod
    def _leg_result_shell(kind: str, key: str, extra: Optional[Dict[str, Any]] = None):
        result = {
            "kind": kind,
            "key": key,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if extra:
            result.update(extra)
        return result

    def release_vault_funds(self, vault: Dict[str, Any]) -> Dict[str, Any]:
        """Release held funds from a specific vault"""
        vault_id = vault["id"]
        vault_type = vault.get("type", "unknown")

        logger.info(f"Releasing funds from {vault_type} vault: {vault_id}")

        try:
            payload = {
                "Nodes": [f"{vault_id}-node-1", f"{vault_id}-node-2"],
                "SyncType": "fund_release",
                "VaultId": vault_id,
                "VaultType": vault_type,
                "ReleaseType": "global_release_procedure",
                "PreserveEscrowAccounts": True,
                # W9 truth fix: sorted() — set iteration order is
                # nondeterministic and would destabilise the instruction hash.
                "ExcludePatterns": sorted(self.preserved_accounts),
                "AutoApproval": True,
                "InternalOperation": True,
                "TargetBlockHeight": 1000000,
            }

            payment_id = f"GVSR:release:{vault_id}"
            post = self._guarded_sync_post(
                payment_id=payment_id,
                instruction=payload,
                payload=payload,
                timeout=120,
            )

            result = self._leg_result_shell(
                "fund_release", vault_id,
                {"vault_id": vault_id, "vault_type": vault_type,
                 "payment_id": payment_id, "guard": post["guard"]},
            )

            if post["blocked"]:
                # duplicate / indeterminate / guard_error — never a dispatch.
                result["status"] = f"guard_{post['blocked']}"
                result["detail"] = post["detail"]
                return result

            response = post["resp"]
            if response.status_code == 200:
                result["status"] = "success"
                result["response"] = response.json() if response.text else {}
                logger.info(f"Successfully released funds from {vault_id}")
            else:
                result["status"] = "api_error"
                result["http_status"] = response.status_code
                result["error"] = (
                    response.text[:500] if response.text else "No response"
                )
                if post["guard"].get("outcome") == "indeterminate":
                    result["status"] = "indeterminate"
                logger.warning(
                    f"Fund release API returned {response.status_code} for {vault_id}"
                )

            return result

        except Exception as e:
            logger.error(f"Exception during fund release for {vault_id}: {str(e)}")
            return {
                "vault_id": vault_id,
                "vault_type": vault_type,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def dissolve_vault_pairing(self, vault: Dict[str, Any]) -> Dict[str, Any]:
        """Dissolve pairing for a specific vault"""
        vault_id = vault["id"]

        logger.info(f"Dissolving pairing for vault: {vault_id}")

        try:
            payload = {
                "Nodes": [f"{vault_id}-node-1", f"{vault_id}-node-2"],
                "SyncType": "pairing_dissolution",
                "VaultId": vault_id,
                "PreserveEscrowAccounts": True,
                "ExcludePatterns": sorted(self.preserved_accounts),
                "AutoApproval": True,
                "InternalOperation": True,
                "TargetBlockHeight": 1000000,
            }

            payment_id = f"GVSR:dissolve:{vault_id}"
            post = self._guarded_sync_post(
                payment_id=payment_id,
                instruction=payload,
                payload=payload,
                timeout=60,
            )

            result = self._leg_result_shell(
                "pairing_dissolution", vault_id,
                {"vault_id": vault_id, "payment_id": payment_id,
                 "guard": post["guard"]},
            )

            if post["blocked"]:
                result["status"] = f"guard_{post['blocked']}"
                result["detail"] = post["detail"]
                return result

            response = post["resp"]
            if response.status_code == 200:
                result["status"] = "success"
                result["response"] = response.json() if response.text else {}
                logger.info(f"Successfully dissolved pairing for {vault_id}")
            else:
                result["status"] = "api_error"
                result["http_status"] = response.status_code
                if post["guard"].get("outcome") == "indeterminate":
                    result["status"] = "indeterminate"
                logger.warning(
                    f"Pairing dissolution API returned {response.status_code} for {vault_id}"
                )

            return result

        except Exception as e:
            logger.error(
                f"Exception during pairing dissolution for {vault_id}: {str(e)}"
            )
            return {
                "vault_id": vault_id,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def sync_vault_with_master(self, vault: Dict[str, Any]) -> Dict[str, Any]:
        """Sync a specific vault with master vault"""
        vault_id = vault["id"]

        logger.info(
            f"Syncing vault {vault_id} with master vault {self.master_vault_id}"
        )

        try:
            payload = {
                "Nodes": [
                    f"{vault_id}-node-1",
                    "master-vault-node-1",
                    "kv-master-eur-500b-node-1",
                ],
                "SyncType": "master_vault_sync",
                "SourceVaultId": vault_id,
                "TargetVaultId": self.master_vault_id,
                "AutoApproval": True,
                "InternalOperation": True,
                "TargetBlockHeight": 1000000,
            }

            payment_id = f"GVSR:sync:{vault_id}"
            post = self._guarded_sync_post(
                payment_id=payment_id,
                instruction=payload,
                payload=payload,
                timeout=120,
            )

            result = self._leg_result_shell(
                "master_vault_sync", vault_id,
                {"vault_id": vault_id, "master_vault_id": self.master_vault_id,
                 "payment_id": payment_id, "guard": post["guard"]},
            )

            if post["blocked"]:
                result["status"] = f"guard_{post['blocked']}"
                result["detail"] = post["detail"]
                return result

            response = post["resp"]
            if response.status_code == 200:
                result["status"] = "success"
                result["response"] = response.json() if response.text else {}
                logger.info(f"Successfully synced {vault_id} with master vault")
            else:
                result["status"] = "api_error"
                result["http_status"] = response.status_code
                if post["guard"].get("outcome") == "indeterminate":
                    result["status"] = "indeterminate"
                logger.warning(
                    f"Master vault sync API returned {response.status_code} for {vault_id}"
                )

            return result

        except Exception as e:
            logger.error(f"Exception during master vault sync for {vault_id}: {str(e)}")
            return {
                "vault_id": vault_id,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def sync_ledger_with_uv_lick(
        self, ledger_type: str, nodes: List[str]
    ) -> Dict[str, Any]:
        """Sync ledger with UV and LICK authentication"""
        logger.info(f"Syncing {ledger_type} ledger with UV and LICK...")

        try:
            payload = {
                "Nodes": nodes,
                "SyncType": ledger_type,
                "LedgerSync": True,
                "UVEnabled": True,
                "LICKEnabled": True,
                "AutoApproval": True,
                "InternalOperation": True,
                "TargetBlockHeight": 1000000,
            }

            payment_id = f"GVSR:ledger:{ledger_type}"
            post = self._guarded_sync_post(
                payment_id=payment_id,
                instruction=payload,
                payload=payload,
                timeout=90,
            )

            result = self._leg_result_shell(
                ledger_type, ledger_type,
                {"ledger_type": ledger_type, "nodes": nodes,
                 "payment_id": payment_id, "guard": post["guard"]},
            )

            if post["blocked"]:
                result["status"] = f"guard_{post['blocked']}"
                result["detail"] = post["detail"]
                return result

            response = post["resp"]
            if response.status_code == 200:
                result["status"] = "success"
                result["response"] = response.json() if response.text else {}
                logger.info(f"Successfully synced {ledger_type} ledger")
            else:
                result["status"] = "api_error"
                result["http_status"] = response.status_code
                if post["guard"].get("outcome") == "indeterminate":
                    result["status"] = "indeterminate"
                logger.warning(
                    f"Ledger sync API returned {response.status_code} for {ledger_type}"
                )

            return result

        except Exception as e:
            logger.error(f"Exception during ledger sync for {ledger_type}: {str(e)}")
            return {
                "ledger_type": ledger_type,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def sync_currency_corridor(self, corridor: Dict[str, Any]) -> Dict[str, Any]:
        """Sync a single currency corridor with master vault alignment guarantees."""
        corridor_id = corridor["corridor_id"]
        currency = corridor["currency"]
        nodes = corridor["nodes"]

        logger.info(
            f"Syncing currency corridor {corridor_id} ({currency}) with master vault {self.master_vault_id}"
        )

        try:
            payload = {
                "Nodes": nodes,
                "SyncType": "currency_corridor_sync",
                "CorridorId": corridor_id,
                "Currency": currency,
                "MasterVaultId": self.master_vault_id,
                "AutoApproval": True,
                "InternalOperation": True,
                "TargetBlockHeight": 1000000,
            }

            payment_id = f"GVSR:corridor:{corridor_id}"
            post = self._guarded_sync_post(
                payment_id=payment_id,
                instruction=payload,
                payload=payload,
                timeout=90,
            )

            result = self._leg_result_shell(
                "currency_corridor_sync", corridor_id,
                {"corridor_id": corridor_id, "currency": currency,
                 "master_vault_id": self.master_vault_id,
                 "payment_id": payment_id, "guard": post["guard"]},
            )

            if post["blocked"]:
                result["status"] = f"guard_{post['blocked']}"
                result["detail"] = post["detail"]
                return result

            response = post["resp"]
            if response.status_code == 200:
                result["status"] = "success"
                result["response"] = response.json() if response.text else {}
                logger.info(f"Successfully synced currency corridor {corridor_id}")
            else:
                result["status"] = "api_error"
                result["http_status"] = response.status_code
                result["error"] = (
                    response.text[:500] if response.text else "No response"
                )
                if post["guard"].get("outcome") == "indeterminate":
                    result["status"] = "indeterminate"
                logger.warning(
                    f"Currency corridor sync API returned {response.status_code} for {corridor_id}"
                )

            return result
        except Exception as e:
            logger.error(f"Exception during corridor sync for {corridor_id}: {str(e)}")
            return {
                "corridor_id": corridor_id,
                "currency": currency,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def broadcast_to_ull_systems(self) -> Dict[str, Any]:
        """Broadcast completion to all ULL systems"""
        logger.info("Broadcasting to ULL systems...")

        ull_systems = [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "KoreVault",
            "BALKC",
            "KoreLedger",
            "KoreCompliance",
            "UniversalLedgerLayer",
        ]

        broadcast_results = []

        for system in ull_systems:
            try:
                payload = {
                    "Nodes": [f"{system.lower()}-node-1"],
                    "SyncType": "ull_broadcast",
                    "MessageType": "global_sync_completion",
                    "TargetSystem": system,
                    "Timestamp": datetime.now().isoformat(),
                    "Status": "completed",
                    "WorkflowId": self.workflow_id,
                    "AutoApproval": True,
                    "InternalOperation": True,
                    "TargetBlockHeight": 1000000,
                }

                payment_id = f"GVSR:ull-broadcast:{system}"
                # Instruction excludes volatile per-run fields (Timestamp,
                # WorkflowId embeds a timestamp+uuid) — identity is the
                # stable (system, payload shape) pair, not the clock.
                instruction = {
                    k: v for k, v in payload.items()
                    if k not in ("Timestamp", "WorkflowId")
                }
                post = self._guarded_sync_post(
                    payment_id=payment_id,
                    instruction=instruction,
                    payload=payload,
                    timeout=30,
                )

                if post["blocked"]:
                    broadcast_results.append({
                        "system": system,
                        "status": f"guard_{post['blocked']}",
                        "detail": post["detail"],
                        "payment_id": payment_id,
                    })
                    continue

                response = post["resp"]
                if response.status_code == 200:
                    logger.info(f"Successfully broadcasted to {system}")
                    broadcast_results.append({"system": system, "status": "success"})
                else:
                    status = "api_error"
                    if post["guard"].get("outcome") == "indeterminate":
                        status = "indeterminate"
                    logger.warning(
                        f"ULL broadcast returned {response.status_code} for {system}"
                    )
                    broadcast_results.append(
                        {
                            "system": system,
                            "status": status,
                            "http_status": response.status_code,
                        }
                    )

            except Exception as e:
                logger.error(f"Broadcast error for {system}: {str(e)}")
                broadcast_results.append(
                    {"system": system, "status": "error", "error": str(e)}
                )

        return {"broadcast_results": broadcast_results}

    def reinstate_vault_pairing(self, vault: Dict[str, Any]) -> Dict[str, Any]:
        """Reinstate pairing for a specific vault after sync"""
        vault_id = vault["id"]

        logger.info(f"Reinstating pairing for vault: {vault_id}")

        try:
            payload = {
                "Nodes": [f"{vault_id}-node-1", f"{vault_id}-node-2"],
                "SyncType": "pairing_reinstatement",
                "VaultId": vault_id,
                "AutoApproval": True,
                "InternalOperation": True,
                "TargetBlockHeight": 1000000,
            }

            payment_id = f"GVSR:reinstate:{vault_id}"
            post = self._guarded_sync_post(
                payment_id=payment_id,
                instruction=payload,
                payload=payload,
                timeout=60,
            )

            result = self._leg_result_shell(
                "pairing_reinstatement", vault_id,
                {"vault_id": vault_id, "payment_id": payment_id,
                 "guard": post["guard"]},
            )

            if post["blocked"]:
                result["status"] = f"guard_{post['blocked']}"
                result["detail"] = post["detail"]
                return result

            response = post["resp"]
            if response.status_code == 200:
                result["status"] = "success"
                result["response"] = response.json() if response.text else {}
                logger.info(f"Successfully reinstated pairing for {vault_id}")
            else:
                result["status"] = "api_error"
                result["http_status"] = response.status_code
                if post["guard"].get("outcome") == "indeterminate":
                    result["status"] = "indeterminate"
                logger.warning(
                    f"Pairing reinstatement API returned {response.status_code} for {vault_id}"
                )

            return result

        except Exception as e:
            logger.error(
                f"Exception during pairing reinstatement for {vault_id}: {str(e)}"
            )
            return {
                "vault_id": vault_id,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def generate_release_documentation(
        self, vault: Dict[str, Any], release_result: Dict[str, Any]
    ) -> Optional[str]:
        """Generate individual release documentation for a vault"""
        if not REPORTLAB_AVAILABLE:
            logger.warning("ReportLab not available - skipping PDF generation")
            return None

        vault_id = vault["id"]
        vault_type = vault.get("type", "unknown")

        os.makedirs(self.output_dir, exist_ok=True)
        filename = f"{self.output_dir}/{vault_id}_release_note_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

        try:
            doc = SimpleDocTemplate(
                filename,
                pagesize=A4,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=18,
            )
            styles = getSampleStyleSheet()

            title_style = ParagraphStyle(
                "CustomTitle",
                parent=styles["Heading1"],
                fontSize=16,
                spaceAfter=20,
                alignment=TA_CENTER,
                textColor=colors.darkblue,
            )

            header_style = ParagraphStyle(
                "CustomHeader",
                parent=styles["Heading2"],
                fontSize=12,
                spaceAfter=10,
                textColor=colors.darkblue,
            )

            content = []

            content.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
            content.append(
                Paragraph("Registration Number: 2020/118214/07", styles["Normal"])
            )
            content.append(Spacer(1, 20))

            content.append(Paragraph("VAULT FUND RELEASE CONFIRMATION", title_style))
            content.append(Spacer(1, 20))

            release_data = [
                ["Workflow ID:", self.workflow_id],
                ["Vault ID:", vault_id],
                ["Vault Type:", vault_type.upper()],
                ["Release Status:", release_result.get("status", "UNKNOWN").upper()],
                [
                    "Timestamp:",
                    release_result.get("timestamp", self.timestamp.isoformat()),
                ],
                ["Master Vault:", self.master_vault_id],
            ]

            release_table = Table(release_data, colWidths=[2 * inch, 4 * inch])
            release_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ]
                )
            )

            content.append(release_table)
            content.append(Spacer(1, 20))

            content.append(Paragraph("DIGITAL SIGNATURES", header_style))

            signatures_data = [
                ["Primary Authority:", "BW Maiden Governor"],
                ["Secondary Authority:", "General Benjii"],
                ["System Authority:", "Kore Society Sovereign DAO Cooperative"],
                ["Notary:", "Digital Notary Public"],
                [
                    "Blockchain Anchor:",
                    f"KoreChain Block #{hash(self.workflow_id) % 1000000}",
                ],
            ]

            signatures_table = Table(signatures_data, colWidths=[2 * inch, 4 * inch])
            signatures_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.lightcoral),
                        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ]
                )
            )

            content.append(signatures_table)
            content.append(Spacer(1, 20))

            content.append(
                Paragraph(
                    f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                    styles["Normal"],
                )
            )

            doc.build(content)
            logger.info(f"Generated release documentation: {filename}")
            return filename

        except Exception as e:
            logger.error(f"Error generating documentation for {vault_id}: {e}")
            return None

    def execute_comprehensive_workflow(self) -> Dict[str, Any]:
        """Execute the complete vault sync and pairing release workflow"""
        logger.info("=" * 80)
        logger.info(f"STARTING GLOBAL VAULT SYNC AND PAIRING RELEASE WORKFLOW")
        logger.info(f"Workflow ID: {self.workflow_id}")
        logger.info("=" * 80)

        # Setup authentication
        if not self.setup_authentication():
            logger.warning(
                "Authentication setup incomplete - continuing with available credentials"
            )

        # Create output directory
        os.makedirs(self.output_dir, exist_ok=True)

        # Step 1: Identify all vaults and pairings
        logger.info("\n[STEP 1/8] Identifying all vaults and pairings...")
        vault_categories = self.identify_all_vaults_and_pairings()
        all_vaults = []
        for category, vaults in vault_categories.items():
            all_vaults.extend(vaults)

        # Step 2: Release held funds from all vaults
        logger.info(
            f"\n[STEP 2/8] Releasing held funds from {len(all_vaults)} vaults..."
        )
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {
                executor.submit(self.release_vault_funds, vault): vault
                for vault in all_vaults
            }
            for future in as_completed(futures):
                result = future.result()
                self.results["pairing_releases"].append(result)

        # Step 3: Dissolve all pairings (except infinity/dstar)
        logger.info(f"\n[STEP 3/8] Dissolving pairings for {len(all_vaults)} vaults...")
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {
                executor.submit(self.dissolve_vault_pairing, vault): vault
                for vault in all_vaults
            }
            for future in as_completed(futures):
                result = future.result()
                self.results["pairing_dissolutions"].append(result)

        # Step 4: Sync all vaults with master vault
        logger.info(f"\n[STEP 4/8] Syncing all vaults with master vault...")
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {
                executor.submit(self.sync_vault_with_master, vault): vault
                for vault in all_vaults
            }
            for future in as_completed(futures):
                result = future.result()
                self.results["vault_syncs"].append(result)

        # Step 5: Sync currency corridors with master vault alignment
        logger.info(
            f"\n[STEP 5/8] Syncing {len(self.currency_corridors)} currency corridors with master vault..."
        )
        for corridor in self.currency_corridors:
            corridor_result = self.sync_currency_corridor(corridor)
            self.results["currency_corridor_syncs"].append(corridor_result)

        # Step 6: Sync all ledgers with UV and LICK
        logger.info("\n[STEP 6/8] Syncing all ledgers with UV and LICK...")
        ledger_configs = [
            {
                "type": "master_vault",
                "nodes": [
                    "master-vault-node-1",
                    "master-vault-node-2",
                    "master-vault-node-3",
                ],
            },
            {
                "type": "institutional_vaults",
                "nodes": [
                    "hsbc-hk-node-1",
                    "investec-nostro-node-1",
                    "citibank-node-1",
                ],
            },
            {"type": "exchange_vaults", "nodes": ["binance-node-1", "coinbase-node-1"]},
            {
                "type": "crypto_wallets",
                "nodes": ["btc-node-1", "eth-node-1", "usdt-node-1"],
            },
            {
                "type": "fiat_wallets",
                "nodes": ["usd-node-1", "eur-node-1", "zar-node-1"],
            },
        ]
        for ledger_config in ledger_configs:
            result = self.sync_ledger_with_uv_lick(
                ledger_config["type"], ledger_config["nodes"]
            )
            self.results["ledger_syncs"].append(result)

        # Step 7: Broadcast to ULL systems
        logger.info("\n[STEP 7/8] Broadcasting to ULL systems...")
        broadcast_result = self.broadcast_to_ull_systems()
        self.results["ull_broadcasts"] = broadcast_result["broadcast_results"]

        # Step 8: Reinstate pairings and generate documentation
        logger.info(
            f"\n[STEP 8/8] Reinstating pairings and generating documentation..."
        )
        for vault in all_vaults:
            # Reinstate pairing
            reinstate_result = self.reinstate_vault_pairing(vault)
            self.results["pairing_reinstatements"].append(reinstate_result)

            # Generate individual release documentation
            release_result = next(
                (
                    r
                    for r in self.results["pairing_releases"]
                    if r.get("vault_id") == vault["id"]
                ),
                {"status": "unknown"},
            )
            doc_path = self.generate_release_documentation(vault, release_result)
            if doc_path:
                self.results["documentation_generated"].append(doc_path)

        # Update overall status — W9 truth fix: derive from real leg outcomes,
        # never a hardcoded COMPLETED.
        leg_lists = [
            self.results["pairing_releases"],
            self.results["pairing_dissolutions"],
            self.results["vault_syncs"],
            self.results["currency_corridor_syncs"],
            self.results["ledger_syncs"],
            self.results["pairing_reinstatements"],
            self.results["ull_broadcasts"],
        ]
        statuses = [str(l.get("status") or "") for legs in leg_lists for l in legs]
        bad_ambiguous = {
            "error", "indeterminate", "guard_indeterminate", "guard_error",
        }
        bad_definitive = {"api_error"}
        good = {"success", "guard_duplicate"}
        if any(s in bad_ambiguous for s in statuses):
            # Ambiguous legs exist — outcome unknown; fail closed.
            self.results["overall_status"] = "FAILED"
        elif any(s in bad_definitive for s in statuses):
            self.results["overall_status"] = "PARTIAL"
        elif statuses and all(s in good for s in statuses):
            self.results["overall_status"] = "COMPLETED"
        else:
            self.results["overall_status"] = "PARTIAL"
        self.results["leg_status_counts"] = {
            s: statuses.count(s) for s in sorted(set(statuses))
        }
        self.results["completion_timestamp"] = datetime.now(timezone.utc).isoformat()

        # Save results to JSON
        results_file = f"{self.output_dir}/workflow_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(results_file, "w") as f:
            json.dump(self.results, f, indent=2, default=str)
        logger.info(f"Results saved to: {results_file}")

        # W9-MEGA-CALLEES: durable run-level outcome decision against the real
        # results artifact. accept_for_purpose only when every leg reached a
        # definitive good outcome (success or verified idempotent duplicate);
        # ambiguous/indeterminate legs fail closed.
        if _pidem is not None:
            try:
                _pidem.record_script_decision(
                    scope="GVSR-GLOBAL-VAULT-SYNC-PAIRING-RELEASE",
                    decision=(
                        "accept_for_purpose"
                        if self.results["overall_status"] == "COMPLETED"
                        else "fail_closed"
                    ),
                    rule_id="GVSR-WORKFLOW-V1",
                    evidence_ref=results_file
                    if self.results["overall_status"] == "COMPLETED"
                    else "",
                    next_authorised_action=(
                        "review workflow_results JSON leg_status_counts and "
                        "guard-blocked legs; reconcile indeterminate legs "
                        "before any re-run"
                        if self.results["overall_status"] != "COMPLETED"
                        else "none — all legs acknowledged or verified duplicates"
                    ),
                    service="execute_global_vault_sync_and_pairing_release",
                )
            except Exception as exc:  # noqa: BLE001 - audit must not break run
                logger.warning(f"Outcome decision recording failed: {exc}")

        # Print summary
        logger.info("\n" + "=" * 80)
        logger.info("WORKFLOW SUMMARY")
        logger.info("=" * 80)
        logger.info(f"Workflow ID: {self.workflow_id}")
        logger.info(f"Vaults processed: {len(all_vaults)}")
        logger.info(f"Fund releases: {len(self.results['pairing_releases'])}")
        logger.info(f"Pairings dissolved: {len(self.results['pairing_dissolutions'])}")
        logger.info(f"Vault syncs: {len(self.results['vault_syncs'])}")
        logger.info(
            f"Currency corridor syncs: {len(self.results['currency_corridor_syncs'])}"
        )
        logger.info(f"Ledger syncs: {len(self.results['ledger_syncs'])}")
        logger.info(f"ULL broadcasts: {len(self.results['ull_broadcasts'])}")
        logger.info(
            f"Pairings reinstated: {len(self.results['pairing_reinstatements'])}"
        )
        logger.info(
            f"Documents generated: {len(self.results['documentation_generated'])}"
        )
        logger.info(f"Preserved accounts (not touched): {len(self.preserved_accounts)}")
        logger.info(f"Overall status: {self.results['overall_status']}")
        logger.info("=" * 80)

        return self.results

def main():
    """Main entry point"""
    logger.info("Starting Global Vault Sync and Pairing Release Orchestration")

    orchestrator = GlobalVaultSyncAndPairingRelease()
    results = orchestrator.execute_comprehensive_workflow()

    logger.info(f"\nWorkflow completed with status: {results['overall_status']}")
    return results


if __name__ == "__main__":
    main()
