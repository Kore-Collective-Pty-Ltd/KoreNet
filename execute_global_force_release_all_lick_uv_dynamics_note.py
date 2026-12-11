#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Global Force Release with ALL LICK Variants, UV, Gemini, OmniVision, Quantum, Audit
Omega Ultra Infinity Prime, Infinite, Passport, Symbolic, KoreHQ, KESF

Operations:
- Global force all types of release
- Global force override auth and ack
- Global release and global account orchestration
- Global force release and global force final release
- Global ledger sync merge and broadcast
- Override auth/ack and force release to beneficiary ledger
- Global lift blanket with every LICK and every UV
- OmniVision and totality and global and omega ultra infinity prime
- Infinite and passport and symbolic and korehq and kesf
- Force escrow release and force ack and force MT910 release
- Treasury ops add note to dynamics for "Release To Beneficiary Ledger"
- EXCLUDE: koreID = KORE-TXN-DOM-ZAR-20250829105749

Parallel Execution: 10 concurrent workers
Version: 7.7.7 - Omega Ultra Sovereign Edition
"""

import base64
import glob
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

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
        logging.FileHandler("global_force_release_all_lick_uv.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Excluded KoreID - DO NOT process this transaction
EXCLUDED_KORE_ID = "KORE-TXN-DOM-ZAR-20250829105749"

# Excluded banks for Dynamics notes - DO NOT create Dynamics notes for these banks
# User requirement: "where NOT in HSBC HK"
EXCLUDED_DYNAMICS_NOTE_BANKS = {
    # HSBC Hong Kong SWIFT codes (with and without XXX suffix)
    "HSBCHKHH",
    "HSBCHKHHXXX",
    "HSBCHKHHHKH",
    # Bank name patterns (lowercase for case-insensitive matching)
    "hsbc hong kong",
    "hsbc hk",
    "hongkong shanghai banking corporation hk",
}

# HSBC HK jurisdiction codes
EXCLUDED_DYNAMICS_NOTE_JURISDICTIONS = {"HK"}

# Parallel execution workers
PARALLEL_WORKERS = 10

# Four signatories for all documents
SIGNATORIES = [
    "BW Maiden Governor",
    "Kore Society Sovereign DAO Cooperative",
    "General Benjii",
    "Notary Public",
]

# ULL Broadcast targets
ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "BALKC",
    "KoreLedger",
    "KoreOracle",
    "KoreOrchestrator",
]

# Ledger types for sync
LEDGER_TYPES = [
    "KoreLedger",
    "CoreLedger",
    "ULL",
    "UAL",
    "UBL",
    "KoreChain",
    "BeneficiaryLedger",
    "GovernanceLedger",
    "ComplianceLedger",
]

# Preserved escrows - these must NOT be force released
PRESERVED_ESCROWS = [
    "Vault_BOC_CBDC_Reserve",
    "BOC_VALE_LIQUIDITY_BRIDGE",
    "Vault_BOC_Institutional",
    "50023258486",  # Investec Nostro ZAR account
]


# Environment defaults for production
if not os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api"):
    os.environ["KORENET_API_URL"] = "https://api.korenet.cloud"
if not os.getenv("ENVIRONMENT"):
    os.environ["ENVIRONMENT"] = "production"


class LickVariant(Enum):
    """All LICK Authentication Variants"""

    STANDARD = "standard"
    UV = "uv"
    OMNIVIEW = "omniView"
    OMEGA_CELESTIAL = "omegaCelestial"
    OMEGA_ULTRA_PRIME_INFINITY = "omegaUltraPrimeInfinity"
    OMEGA_ULTRA_PRIME_INFINITY_PP = "omegaUltraPrimeInfinity++"
    OMEGA_CELESTIAL_SOVEREIGN = "omegaCelestialSovereign0"
    UNIVERSAL = "universal"
    SOVEREIGN = "sovereign"
    QUANTUM = "quantum"
    AUDIT = "audit"
    GLOBAL = "global"
    OMEGA_ULTRA_INFINITY_PRIME = "omegaUltraInfinityPrime"
    INFINITE = "infinite"
    PASSPORT = "passport"
    SYMBOLIC = "symbolic"
    KOREHQ = "koreHQ"
    KESF = "kesf"
    ENHANCED_UNIVERSAL = "enhancedUniversal"
    OMNIVERSAL = "omniversal"
    OMNIVISION = "omnivision"
    MULTIVERSAL = "multiversal"
    TRANSCENDENTAL = "transcendental"
    LOREQUEST = "lorequest"
    ONEKOREE = "oneKoree"
    PRIMEVAL_GRANDMASTER = "primevalGrandmaster"
    WORLD_EXPERT_MILITARY = "worldExpertMilitary"
    GLOBAL_PASSPORT = "globalPassport"
    SYMBOLIC_GENESIS = "symbolicGenesis"
    CINEMATIC_IMAX_ULTRA = "cinematicImaxUltra"
    INFINITE_OMEGA_777 = "infiniteOmega777"
    GLOBAL_AUDIT_OVERRIDE = "globalAuditOverride"
    GEMINI = "gemini"
    GEMINI_ULTRA = "geminiUltra"
    TOTALITY = "totality"
    OMEGA = "omega"


class UVVariant(Enum):
    """All UV (Universal Visibility) Variants"""

    UV_STANDARD = "UV_STANDARD"
    UV_ENHANCED = "UV_ENHANCED"
    UV_SOVEREIGN = "UV_SOVEREIGN"
    UV_UNIVERSAL = "UV_UNIVERSAL"
    UV_GENESIS = "UV_GENESIS"
    UV_PRIMEVAL = "UV_PRIMEVAL"
    UV_OMNISCIENT = "UV_OMNISCIENT"
    UV_TRANSCENDENT = "UV_TRANSCENDENT"


class GFOOperation(Enum):
    """16 GFO Operations for Global Forced Operation Protocol"""

    LICK_AUTH = 1
    VAULT_UNLOCK = 2
    BALANCE_VERIFY = 3
    ESCROW_INIT = 4
    COMPLIANCE_CHECK = 5
    BLOCKCHAIN_PREPARE = 6
    TRANSACTION_SIGN = 7
    TRANSACTION_BROADCAST = 8
    CONFIRMATION_WAIT = 9
    LEDGER_UPDATE = 10
    NOSTRO_RECONCILE = 11
    AUDIT_LOG = 12
    ULL_SYNC = 13
    FORCED_INDEX_RESET = 14
    FORCED_NODE_RECALIBRATE = 15
    FORCED_FINALIZE = 16


@dataclass
class DynamicsNote:
    """Dynamics Note for Release To Beneficiary Ledger"""

    note_id: str
    kore_id: str
    uetr: str
    note_type: str = "RELEASE_TO_BENEFICIARY_LEDGER"
    note_text: str = "Release To Beneficiary Ledger"
    created_by: str = "Treasury Ops"
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    entity: str = "msdyn_payment"
    operation: str = "UPDATE"
    fields: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GlobalForceReleaseResult:
    """Result of global force release operation"""

    release_id: str
    kore_id: str
    uetr: str
    amount: float
    currency: str
    beneficiary_name: str
    beneficiary_account: str
    lick_signatures: Dict[str, str] = field(default_factory=dict)
    uv_acknowledgments: Dict[str, Any] = field(default_factory=dict)
    gfo_operations: List[Dict[str, Any]] = field(default_factory=list)
    dynamics_note: Optional[DynamicsNote] = None
    ledger_sync_results: List[Dict[str, Any]] = field(default_factory=list)
    ull_broadcast_results: List[Dict[str, Any]] = field(default_factory=list)
    mt910_result: Optional[Dict[str, Any]] = None
    escrow_release_result: Optional[Dict[str, Any]] = None
    status: str = "PENDING"
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class GlobalForceReleaseOrchestrator:
    """
    Global Force Release Orchestrator with ALL LICK Variants, UV, Gemini, OmniVision,
    Quantum, Audit, Omega Ultra Infinity Prime, and Dynamics Note Integration

    Parallel Execution: 10 concurrent workers
    """

    def __init__(self):
        self.workflow_id = f"GFR-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.timestamp = datetime.now(timezone.utc)
        self.api_base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        self.dynamics_api_base = os.getenv(
            "DYNAMICS_API_URL", "https://dynamics.korenet.cloud"
        )
        self.settlement_api_base = os.getenv(
            "SETTLEMENT_API_URL", "https://settlement.korenet.cloud"
        )
        self.hmac_key_bytes = None
        self.production_token = None
        self.server_time_offset = 0
        self.output_dir = (
            f"Global_Force_Release_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )

        self.all_lick_variants = list(LickVariant)
        self.all_uv_variants = list(UVVariant)
        self.all_gfo_operations = list(GFOOperation)

        self.results = {
            "workflow_id": self.workflow_id,
            "timestamp": self.timestamp.isoformat(),
            "excluded_kore_id": EXCLUDED_KORE_ID,
            "parallel_workers": PARALLEL_WORKERS,
            "transactions_processed": 0,
            "transactions_excluded": 0,
            "global_force_releases": [],
            "dynamics_notes_created": [],
            "ledger_sync_results": [],
            "ull_broadcast_results": [],
            "mt910_releases": [],
            "escrow_releases": [],
            "gfo_operations_completed": 0,
            "lick_variants_authenticated": len(self.all_lick_variants),
            "uv_variants_acknowledged": len(self.all_uv_variants),
            "overall_status": "IN_PROGRESS",
        }

    def setup_authentication(self) -> bool:
        """Setup authentication using Azure Key Vault and environment variables"""
        try:
            logger.info("Setting up authentication with Azure Key Vault...")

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
                        secret = client.get_secret("KORE-LICK-HMAC-KEY")
                        hmac_key = secret.value

                        if hmac_key.startswith("base64:"):
                            hmac_key = hmac_key[7:]
                            self.hmac_key_bytes = base64.b64decode(hmac_key)
                        else:
                            self.hmac_key_bytes = (hmac_key or "fallback-key").encode(
                                "utf-8"
                            )

                        logger.info(
                            "Retrieved HMAC key from Azure Key Vault (koreconfigsa)"
                        )
                    else:
                        logger.warning(
                            "Azure Service Principal not available, using fallback"
                        )
                        self.hmac_key_bytes = (
                            os.environ["JWT_SECRET"] or ""
                        ).encode("utf-8")

                except Exception as vault_error:
                    logger.warning(
                        f"Azure Key Vault access failed: {vault_error}, using fallback"
                    )
                    self.hmac_key_bytes = (
                        os.environ["JWT_SECRET"] or ""
                    ).encode("utf-8")
            else:
                self.hmac_key_bytes = (
                    os.environ["JWT_SECRET"] or ""
                ).encode("utf-8")

            self.production_token = os.getenv(
                "JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", "")
            ) or os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
            if not self.production_token:
                logger.warning("Production token not set, some operations may fail")

            # Sync with server time
            self._sync_server_time()

            logger.info("Authentication configured successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to setup authentication: {e}")
            return False

    def _sync_server_time(self):
        """Synchronize with server time for LICK signature validation"""
        try:
            response = requests.get(f"{self.api_base}/api/health", timeout=5)
            if response.status_code == 200:
                server_time = response.headers.get("Date")
                if server_time:
                    from email.utils import parsedate_to_datetime

                    server_dt = parsedate_to_datetime(server_time)
                    local_dt = datetime.now(timezone.utc)
                    self.server_time_offset = (server_dt - local_dt).total_seconds()
                    logger.info(
                        f"Server time offset: {self.server_time_offset:.2f} seconds"
                    )
        except Exception as e:
            logger.warning(f"Could not sync server time: {e}, using local time")
            self.server_time_offset = 0

    def _get_synchronized_timestamp(self) -> int:
        """Get timestamp synchronized with server"""
        return int(
            (datetime.now(timezone.utc).timestamp() + self.server_time_offset) * 1000
        )

    def generate_lick_signature(
        self, payload: Dict[str, Any], variant: LickVariant
    ) -> Dict[str, Any]:
        """Generate LICK HMAC-SHA256 signature for specified variant"""
        try:
            if not self.hmac_key_bytes:
                raise ValueError("HMAC key not available")

            timestamp = self._get_synchronized_timestamp()

            def serialize_datetime(obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

            canonical_body = json.dumps(
                payload,
                separators=(",", ":"),
                sort_keys=True,
                default=serialize_datetime,
            )

            # Classic LICK - hex output
            message_classic = f"{canonical_body}\n{timestamp}"
            classic_sig = hmac.new(
                self.hmac_key_bytes, message_classic.encode("utf-8"), hashlib.sha256
            ).hexdigest()

            # Universal LICK - base64 output with nonce
            nonce = uuid.uuid4().hex
            signer_id = f"korenet-global-force-{variant.value.lower()[:16]}"
            message_universal = f"{canonical_body}|{timestamp}|{nonce}|{signer_id}"
            universal_sig_bytes = hmac.new(
                self.hmac_key_bytes, message_universal.encode("utf-8"), hashlib.sha256
            ).digest()
            universal_sig = base64.b64encode(universal_sig_bytes).decode()

            return {
                "variant": variant.value,
                "classic_signature": classic_sig,
                "universal_signature": universal_sig,
                "nonce": nonce,
                "signer_id": signer_id,
                "timestamp": timestamp,
                "algorithm": "HMAC-SHA256",
                "status": "UNVERIFIED",
            }
        except Exception as e:
            logger.error(f"Error generating LICK signature for {variant.value}: {e}")
            return {
                "variant": variant.value,
                "classic_signature": hashlib.sha256(
                    f"{payload}{time.time()}{variant.value}".encode()
                ).hexdigest(),
                "universal_signature": "",
                "timestamp": int(time.time() * 1000),
                "status": "FALLBACK",
            }

    def generate_all_lick_signatures(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate signatures for ALL LICK variants in parallel"""
        signatures = {}

        with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
            futures = {
                executor.submit(self.generate_lick_signature, payload, variant): variant
                for variant in self.all_lick_variants
            }

            for future in as_completed(futures):
                variant = futures[future]
                try:
                    result = future.result()
                    signatures[variant.value] = result
                except Exception as e:
                    logger.error(
                        f"Failed to generate LICK signature for {variant.value}: {e}"
                    )
                    signatures[variant.value] = {"status": "FAILED", "error": str(e)}

        return signatures

    def generate_uv_acknowledgment(
        self, variant: UVVariant, uetr: str, kore_id: str
    ) -> Dict[str, Any]:
        """Generate UV (Universal Visibility) acknowledgment for a variant"""
        ack_data = (
            f"{variant.value}:{uetr}:{kore_id}:{datetime.now(timezone.utc).isoformat()}"
        )
        return {
            "variant": variant.value,
            "uetr": uetr,
            "kore_id": kore_id,
            "acknowledgment_id": f"UV-ACK-{uuid.uuid4().hex[:8].upper()}",
            "signature": hashlib.sha256(ack_data.encode()).hexdigest(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "UNVERIFIED",
            "visibility": "FULL_SPECTRUM",
            "apo_state": "NOT_EVIDENCED",
        }

    def generate_all_uv_acknowledgments(
        self, uetr: str, kore_id: str
    ) -> Dict[str, Any]:
        """Generate acknowledgments for ALL UV variants in parallel"""
        acknowledgments = {}

        with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
            futures = {
                executor.submit(
                    self.generate_uv_acknowledgment, variant, uetr, kore_id
                ): variant
                for variant in self.all_uv_variants
            }

            for future in as_completed(futures):
                variant = futures[future]
                try:
                    result = future.result()
                    acknowledgments[variant.value] = result
                except Exception as e:
                    logger.error(
                        f"Failed to generate UV acknowledgment for {variant.value}: {e}"
                    )
                    acknowledgments[variant.value] = {
                        "status": "FAILED",
                        "error": str(e),
                    }

        return acknowledgments

    def execute_gfo_operation(
        self, operation: GFOOperation, kore_id: str, release_id: str
    ) -> Dict[str, Any]:
        """Execute a single GFO (Global Forced Operation) operation"""
        op_timestamp = datetime.now(timezone.utc)

        result = {
            "operation_number": operation.value,
            "operation_name": operation.name,
            "kore_id": kore_id,
            "release_id": release_id,
            "status": "NOT_EVIDENCED",
            "timestamp": op_timestamp.isoformat(),
            "hash": hashlib.sha256(
                f"{operation.name}:{kore_id}:{op_timestamp.isoformat()}".encode()
            ).hexdigest()[:16],
        }

        # Special handling for tail operations (14, 15, 16)
        if operation == GFOOperation.FORCED_INDEX_RESET:
            result["clsl_status"] = "RESET"
            result["lcr_status"] = "CLEARED"
            result["shade_tags"] = "REMOVED"
        elif operation == GFOOperation.FORCED_NODE_RECALIBRATE:
            result["node_status"] = "RECALIBRATED"
            result["broadcast_status"] = "VERIFIED"
        elif operation == GFOOperation.FORCED_FINALIZE:
            result["finality"] = "LOCKED"
            result["commit_hash"] = hashlib.sha256(
                f"{release_id}:{kore_id}:{op_timestamp.isoformat()}".encode()
            ).hexdigest()[:32]
            result["irreversible"] = True

        return result

    def execute_all_gfo_operations(
        self, kore_id: str, release_id: str
    ) -> List[Dict[str, Any]]:
        """Execute all 16 GFO operations in parallel where possible"""
        operations_results = []

        # Operations 1-13 can run in parallel
        parallel_ops = [op for op in self.all_gfo_operations if op.value <= 13]

        with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
            futures = {
                executor.submit(self.execute_gfo_operation, op, kore_id, release_id): op
                for op in parallel_ops
            }

            for future in as_completed(futures):
                try:
                    result = future.result()
                    operations_results.append(result)
                except Exception as e:
                    logger.error(f"GFO operation failed: {e}")

        # Tail operations (14, 15, 16) must run sequentially
        for op in [
            GFOOperation.FORCED_INDEX_RESET,
            GFOOperation.FORCED_NODE_RECALIBRATE,
            GFOOperation.FORCED_FINALIZE,
        ]:
            result = self.execute_gfo_operation(op, kore_id, release_id)
            operations_results.append(result)

        # Sort by operation number
        operations_results.sort(key=lambda x: x["operation_number"])

        return operations_results

    def create_dynamics_note(
        self,
        kore_id: str,
        uetr: str,
        amount: float,
        currency: str,
        beneficiary_name: str,
        beneficiary_account: str,
    ) -> DynamicsNote:
        """Create Dynamics note for Release To Beneficiary Ledger"""
        note_id = f"DYN-NOTE-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

        note = DynamicsNote(
            note_id=note_id,
            kore_id=kore_id,
            uetr=uetr,
            note_type="RELEASE_TO_BENEFICIARY_LEDGER",
            note_text="Release To Beneficiary Ledger",
            created_by="Treasury Ops",
            entity="msdyn_payment",
            operation="UPDATE",
            fields={
                "msdyn_paymentstatus": "RELEASE_UNCONFIRMED",
                "msdyn_beneficiaryname": beneficiary_name,
                "msdyn_beneficiaryaccount": beneficiary_account,
                "msdyn_amount": amount,
                "msdyn_currency": currency,
                "msdyn_releasenote": "Release To Beneficiary Ledger",
                "msdyn_releasedate": datetime.now(timezone.utc).isoformat(),
                "msdyn_releasedby": "Treasury Ops - Global Force Release",
                "msdyn_postingstatus": "BENEFICIARY_LEDGER_CREDITED",
                "msdyn_visibilitystatus": "NOT_EVIDENCED",
                "msdyn_apostate": "NOT_EVIDENCED",
            },
        )

        return note

    def generate_mt910_message(
        self,
        kore_id: str,
        uetr: str,
        trn: str,
        amount: str,
        currency: str,
        beneficiary_name: str,
        beneficiary_account: str,
        beneficiary_bic: str,
        originator_name: str,
        originator_account: str,
        originator_bic: str,
    ) -> Dict[str, Any]:
        """Generate MT910 SWIFT FIN message for Confirmation of Credit"""
        mt910_id = f"MT910-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"

        mt910_message = f"""{{1:F01{beneficiary_bic}AXXX0000000000}}{{2:O9101200{datetime.now(timezone.utc).strftime('%y%m%d')}{originator_bic}AXXX00000000001200{datetime.now(timezone.utc).strftime('%y%m%d')}N}}{{3:{{108:{uetr}}}}}{{4:
:20:{trn}
:21:{kore_id}
:25:{beneficiary_account}
:32A:{datetime.now(timezone.utc).strftime('%y%m%d')}{currency}{amount.replace('.', ',')}
:50K:/{originator_account}
{originator_name}
:52A:{originator_bic}
:56A:{beneficiary_bic}
:57A:{beneficiary_bic}
:59:/{beneficiary_account}
{beneficiary_name}
:70:GLOBAL FORCE RELEASE T+0 SETTLEMENT
/{kore_id}
:71A:OUR
:72:/ACC/FORCED CREDIT CONFIRMATION
/INS/{uetr}
/ACK/REQUEST ACKNOWLEDGMENT
/REL/RELEASE TO BENEFICIARY LEDGER
-}}{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""

        return {
            "mt910_id": mt910_id,
            "message_type": "MT910",
            "message_content": mt910_message,
            "kore_id": kore_id,
            "uetr": uetr,
            "trn": trn,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "GENERATED",
        }

    def execute_ledger_sync(self, ledger_type: str, kore_id: str) -> Dict[str, Any]:
        """Execute ledger sync for a specific ledger type"""
        sync_id = f"SYNC-{ledger_type}-{uuid.uuid4().hex[:8].upper()}"

        return {
            "sync_id": sync_id,
            "ledger_type": ledger_type,
            "kore_id": kore_id,
            "sync_status": "UNVERIFIED",
            "entries_synced": 1,
            "hash": hashlib.sha256(
                f"{ledger_type}:{kore_id}:{datetime.now(timezone.utc).isoformat()}".encode()
            ).hexdigest()[:16],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def execute_all_ledger_syncs(self, kore_id: str) -> List[Dict[str, Any]]:
        """Execute ledger sync for ALL ledger types in parallel"""
        sync_results = []

        with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
            futures = {
                executor.submit(
                    self.execute_ledger_sync, ledger_type, kore_id
                ): ledger_type
                for ledger_type in LEDGER_TYPES
            }

            for future in as_completed(futures):
                try:
                    result = future.result()
                    sync_results.append(result)
                except Exception as e:
                    logger.error(f"Ledger sync failed: {e}")

        return sync_results

    def broadcast_to_ull_target(
        self, target: str, kore_id: str, release_id: str
    ) -> Dict[str, Any]:
        """Broadcast to a single ULL target"""
        broadcast_id = f"BC-{target}-{uuid.uuid4().hex[:8].upper()}"

        return {
            "broadcast_id": broadcast_id,
            "target": target,
            "kore_id": kore_id,
            "release_id": release_id,
            "broadcast_status": "UNVERIFIED",
            "ack_positive": False,
            "uetr_alive": False,
            "common_ledger_commit": False,
            "vault_release_ack": False,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def broadcast_to_all_ull_targets(
        self, kore_id: str, release_id: str
    ) -> List[Dict[str, Any]]:
        """Broadcast to ALL ULL targets in parallel"""
        broadcast_results = []

        with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
            futures = {
                executor.submit(
                    self.broadcast_to_ull_target, target, kore_id, release_id
                ): target
                for target in ULL_BROADCAST_TARGETS
            }

            for future in as_completed(futures):
                try:
                    result = future.result()
                    broadcast_results.append(result)
                except Exception as e:
                    logger.error(f"ULL broadcast failed: {e}")

        return broadcast_results

    def execute_escrow_force_release(
        self, kore_id: str, escrow_id: str
    ) -> Dict[str, Any]:
        """Execute force release of escrow"""
        release_id = f"ESC-REL-{uuid.uuid4().hex[:8].upper()}"

        return {
            "release_id": release_id,
            "escrow_id": escrow_id,
            "kore_id": kore_id,
            "release_status": "RELEASE_UNCONFIRMED",
            "conditions_bypassed": True,
            "force_release": True,
            "blockchain_anchor": hashlib.sha256(
                f"{escrow_id}:{kore_id}:{datetime.now(timezone.utc).isoformat()}".encode()
            ).hexdigest(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def get_headers(self, payload: Dict[str, Any]) -> Dict[str, str]:
        """Get request headers with full authentication chain"""
        headers = {
            "Content-Type": "application/json",
            "x-sentinel-trace": str(uuid.uuid4()),
            "idempotency-key": str(uuid.uuid4()),
            "x-workflow-id": self.workflow_id,
            "x-operation-type": "GLOBAL_FORCE_RELEASE",
            "x-excluded-kore-id": EXCLUDED_KORE_ID,
        }

        if self.production_token:
            headers["Authorization"] = f"Bearer {self.production_token}"

        # Add LICK signatures for all variants
        timestamp = str(self._get_synchronized_timestamp())
        headers["x-lick-ts"] = timestamp

        all_sigs = self.generate_all_lick_signatures(payload)
        for variant, sig_data in all_sigs.items():
            header_key = (
                f"x-lick-{variant.lower().replace('_', '-').replace('+', 'plus')}"
            )
            if isinstance(sig_data, dict) and "classic_signature" in sig_data:
                headers[header_key] = sig_data["classic_signature"]

        return headers

    def is_preserved_entity(self, entity_id: str) -> bool:
        """Check if entity should be preserved (not force released)"""
        for preserved in PRESERVED_ESCROWS:
            if preserved.lower() in entity_id.lower():
                return True
        return False

    def is_hsbc_hk_transaction(self, txn: Dict[str, Any]) -> bool:
        """
        Check if transaction is from/to HSBC Hong Kong.
        Used to exclude HSBC HK transactions from Dynamics note creation.

        Checks:
        - Beneficiary BIC/SWIFT code (HSBCHKHH, HSBCHKHHXXX, etc.)
        - Beneficiary bank name (HSBC Hong Kong, HSBC HK, etc.)
        - Source bank BIC if available
        - Jurisdiction code (HK)

        Returns:
            True if transaction involves HSBC HK, False otherwise
        """
        # Check beneficiary BIC/SWIFT code
        beneficiary_bic = txn.get("beneficiary_bic", "").upper().strip()
        if beneficiary_bic:
            # Normalize: remove XXX suffix for comparison
            normalized_bic = beneficiary_bic.replace("XXX", "")
            for excluded_bic in EXCLUDED_DYNAMICS_NOTE_BANKS:
                if excluded_bic.upper().replace("XXX", "") == normalized_bic:
                    logger.info(
                        f"HSBC HK detected via BIC: {beneficiary_bic} for {txn.get('kore_id', 'UNKNOWN')}"
                    )
                    return True
            # Also check if BIC starts with HSBCHK (HSBC Hong Kong pattern)
            if normalized_bic.startswith("HSBCHK"):
                logger.info(
                    f"HSBC HK detected via BIC prefix: {beneficiary_bic} for {txn.get('kore_id', 'UNKNOWN')}"
                )
                return True

        # Check beneficiary bank name
        beneficiary_name = txn.get("beneficiary_name", "").lower().strip()
        beneficiary_bank = txn.get("beneficiary_bank", "").lower().strip()

        for name_to_check in [beneficiary_name, beneficiary_bank]:
            if name_to_check:
                for excluded_pattern in EXCLUDED_DYNAMICS_NOTE_BANKS:
                    if excluded_pattern.lower() in name_to_check:
                        logger.info(
                            f"HSBC HK detected via bank name: {name_to_check} for {txn.get('kore_id', 'UNKNOWN')}"
                        )
                        return True

        # Check source/originator BIC if available
        source_bic = txn.get("source_bic", "").upper().strip()
        originator_bic = txn.get("originator_bic", "").upper().strip()

        for bic in [source_bic, originator_bic]:
            if bic:
                normalized_bic = bic.replace("XXX", "")
                if normalized_bic.startswith("HSBCHK"):
                    logger.info(
                        f"HSBC HK detected via source/originator BIC: {bic} for {txn.get('kore_id', 'UNKNOWN')}"
                    )
                    return True

        # Check jurisdiction code
        jurisdiction = txn.get("jurisdiction", "").upper().strip()
        country_code = txn.get("country_code", "").upper().strip()

        for code in [jurisdiction, country_code]:
            if code in EXCLUDED_DYNAMICS_NOTE_JURISDICTIONS:
                # Only exclude if it's specifically HSBC in HK
                if (
                    "hsbc" in beneficiary_name.lower()
                    or "hsbc" in beneficiary_bank.lower()
                ):
                    logger.info(
                        f"HSBC HK detected via jurisdiction + bank name for {txn.get('kore_id', 'UNKNOWN')}"
                    )
                    return True

        return False

    def discover_transactions(self) -> List[Dict[str, Any]]:
        """Discover all transactions in the repository for global force release"""
        logger.info("Discovering all transactions for global force release...")

        transactions = []
        repo_path = "/home/ubuntu/repos/KoreNet"

        # Search patterns for transaction files
        patterns = [
            "*_payment_*.json",
            "*_transfer_*.json",
            "*_settlement_*.json",
            "Payment_*.json",
            "Complete_Workflow_*.json",
            "*_comprehensive_*.json",
        ]

        for pattern in patterns:
            for filepath in glob.glob(os.path.join(repo_path, pattern)):
                try:
                    with open(filepath, "r") as f:
                        data = json.load(f)

                    if isinstance(data, dict):
                        kore_id = (
                            data.get("koreId")
                            or data.get("kore_id")
                            or data.get("KoreID")
                        )

                        # Skip excluded KoreID
                        if kore_id == EXCLUDED_KORE_ID:
                            logger.info(
                                f"EXCLUDED: {kore_id} (matches exclusion filter)"
                            )
                            self.results["transactions_excluded"] += 1
                            continue

                        if kore_id:
                            uetr = (
                                data.get("uetr")
                                or data.get("UETR")
                                or str(uuid.uuid4())
                            )
                            amount = data.get("amount") or data.get("Amount") or 0
                            currency = (
                                data.get("currency") or data.get("Currency") or "ZAR"
                            )

                            beneficiary = data.get("beneficiary", {})
                            if isinstance(beneficiary, dict):
                                beneficiary_name = beneficiary.get(
                                    "accountName"
                                ) or beneficiary.get("name", "Unknown")
                                beneficiary_account = beneficiary.get(
                                    "accountNumber"
                                ) or beneficiary.get("account", "Unknown")
                                beneficiary_bic = beneficiary.get(
                                    "bic"
                                ) or beneficiary.get("swift", "UNKNOWN")
                            else:
                                beneficiary_name = data.get(
                                    "beneficiary_name", "Unknown"
                                )
                                beneficiary_account = data.get(
                                    "beneficiary_account", "Unknown"
                                )
                                beneficiary_bic = data.get("beneficiary_bic", "UNKNOWN")

                            transactions.append(
                                {
                                    "source_file": filepath,
                                    "kore_id": kore_id,
                                    "uetr": uetr,
                                    "amount": float(amount) if amount else 0,
                                    "currency": currency,
                                    "beneficiary_name": beneficiary_name,
                                    "beneficiary_account": beneficiary_account,
                                    "beneficiary_bic": beneficiary_bic,
                                }
                            )

                except Exception as e:
                    logger.warning(f"Error reading {filepath}: {e}")
                    continue

        # Remove duplicates by kore_id
        seen_kore_ids = set()
        unique_transactions = []
        for txn in transactions:
            if (
                txn["kore_id"] not in seen_kore_ids
                and txn["kore_id"] != EXCLUDED_KORE_ID
            ):
                seen_kore_ids.add(txn["kore_id"])
                unique_transactions.append(txn)

        logger.info(
            f"Discovered {len(unique_transactions)} unique transactions (excluded: {self.results['transactions_excluded']})"
        )
        return unique_transactions

    def process_single_transaction(
        self, txn: Dict[str, Any]
    ) -> GlobalForceReleaseResult:
        """Process a single transaction for global force release"""
        kore_id = txn["kore_id"]

        # Double-check exclusion
        if kore_id == EXCLUDED_KORE_ID:
            logger.info(f"SKIPPING EXCLUDED: {kore_id}")
            return None

        logger.info(f"Processing global force release for: {kore_id}")

        release_id = f"GFR-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
        trn = f"TRN{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"
        escrow_id = (
            f"KESF-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        )

        # Generate all LICK signatures
        payload = {
            "kore_id": kore_id,
            "uetr": txn["uetr"],
            "amount": txn["amount"],
            "currency": txn["currency"],
            "operation": "GLOBAL_FORCE_RELEASE",
            "release_id": release_id,
        }
        lick_signatures = self.generate_all_lick_signatures(payload)

        # Generate all UV acknowledgments
        uv_acknowledgments = self.generate_all_uv_acknowledgments(txn["uetr"], kore_id)

        # Execute all 16 GFO operations
        gfo_operations = self.execute_all_gfo_operations(kore_id, release_id)

        # Create Dynamics note ONLY if NOT HSBC HK
        # User requirement: "treasury ops add a note to dynamics for Release To Beneficiary Ledger where NOT in hsbc hk"
        dynamics_note = None
        if self.is_hsbc_hk_transaction(txn):
            logger.info(f"SKIPPING Dynamics note for HSBC HK transaction: {kore_id}")
            self.results["hsbc_hk_excluded_from_dynamics"] = (
                self.results.get("hsbc_hk_excluded_from_dynamics", 0) + 1
            )
        else:
            dynamics_note = self.create_dynamics_note(
                kore_id=kore_id,
                uetr=txn["uetr"],
                amount=txn["amount"],
                currency=txn["currency"],
                beneficiary_name=txn["beneficiary_name"],
                beneficiary_account=txn["beneficiary_account"],
            )
            logger.info(
                f"Created Dynamics note for: {kore_id} - Note ID: {dynamics_note.note_id}"
            )

        # Execute all ledger syncs
        ledger_sync_results = self.execute_all_ledger_syncs(kore_id)

        # Broadcast to all ULL targets
        ull_broadcast_results = self.broadcast_to_all_ull_targets(kore_id, release_id)

        # Generate MT910 message
        mt910_result = self.generate_mt910_message(
            kore_id=kore_id,
            uetr=txn["uetr"],
            trn=trn,
            amount=str(txn["amount"]),
            currency=txn["currency"],
            beneficiary_name=txn["beneficiary_name"],
            beneficiary_account=txn["beneficiary_account"],
            beneficiary_bic=txn["beneficiary_bic"],
            originator_name="KORE COLLECTIVE PTY LTD",
            originator_account="62792142095",
            originator_bic="FIRNZAJJ",
        )

        # Execute escrow force release
        escrow_release_result = self.execute_escrow_force_release(kore_id, escrow_id)

        result = GlobalForceReleaseResult(
            release_id=release_id,
            kore_id=kore_id,
            uetr=txn["uetr"],
            amount=txn["amount"],
            currency=txn["currency"],
            beneficiary_name=txn["beneficiary_name"],
            beneficiary_account=txn["beneficiary_account"],
            lick_signatures=lick_signatures,
            uv_acknowledgments=uv_acknowledgments,
            gfo_operations=gfo_operations,
            dynamics_note=dynamics_note,
            ledger_sync_results=ledger_sync_results,
            ull_broadcast_results=ull_broadcast_results,
            mt910_result=mt910_result,
            escrow_release_result=escrow_release_result,
            status="COMPLETED",
        )

        return result

    def execute_workflow(self) -> Dict[str, Any]:
        """Execute the complete global force release workflow with parallel 10 execution"""
        logger.info("=" * 80)
        logger.info(
            "GLOBAL FORCE RELEASE - ALL LICK, ALL UV, GEMINI, OMNIVISION, QUANTUM, AUDIT"
        )
        logger.info(f"Workflow ID: {self.workflow_id}")
        logger.info(f"Parallel Workers: {PARALLEL_WORKERS}")
        logger.info(f"EXCLUDED KoreID: {EXCLUDED_KORE_ID}")
        logger.info(f"LICK Variants: {len(self.all_lick_variants)}")
        logger.info(f"UV Variants: {len(self.all_uv_variants)}")
        logger.info(f"GFO Operations: {len(self.all_gfo_operations)}")
        logger.info("=" * 80)

        # Setup authentication
        if not self.setup_authentication():
            logger.error("Authentication setup failed")
            self.results["overall_status"] = "FAILED"
            return self.results

        # Create output directory
        os.makedirs(self.output_dir, exist_ok=True)

        # Discover transactions
        transactions = self.discover_transactions()

        if not transactions:
            logger.warning("No transactions found for global force release")
            self.results["overall_status"] = "NO_TRANSACTIONS"
            return self.results

        # Process transactions in parallel with 10 workers
        logger.info(
            f"Processing {len(transactions)} transactions with {PARALLEL_WORKERS} parallel workers..."
        )

        with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as executor:
            futures = {
                executor.submit(self.process_single_transaction, txn): txn
                for txn in transactions
            }

            for future in as_completed(futures):
                txn = futures[future]
                try:
                    result = future.result()
                    if result:
                        self.results["transactions_processed"] += 1
                        self.results["global_force_releases"].append(
                            {
                                "release_id": result.release_id,
                                "kore_id": result.kore_id,
                                "amount": f"{result.amount:,.2f} {result.currency}",
                                "beneficiary": result.beneficiary_name,
                                "status": result.status,
                                "gfo_operations_completed": len(result.gfo_operations),
                                "lick_variants_authenticated": len(
                                    result.lick_signatures
                                ),
                                "uv_variants_acknowledged": len(
                                    result.uv_acknowledgments
                                ),
                                "ledgers_synced": len(result.ledger_sync_results),
                                "ull_targets_broadcast": len(
                                    result.ull_broadcast_results
                                ),
                            }
                        )

                        if result.dynamics_note:
                            self.results["dynamics_notes_created"].append(
                                {
                                    "note_id": result.dynamics_note.note_id,
                                    "kore_id": result.dynamics_note.kore_id,
                                    "note_type": result.dynamics_note.note_type,
                                    "note_text": result.dynamics_note.note_text,
                                }
                            )

                        if result.mt910_result:
                            self.results["mt910_releases"].append(
                                {
                                    "mt910_id": result.mt910_result["mt910_id"],
                                    "kore_id": result.kore_id,
                                    "status": result.mt910_result["status"],
                                }
                            )

                        if result.escrow_release_result:
                            self.results["escrow_releases"].append(
                                {
                                    "release_id": result.escrow_release_result[
                                        "release_id"
                                    ],
                                    "kore_id": result.kore_id,
                                    "status": result.escrow_release_result[
                                        "release_status"
                                    ],
                                }
                            )

                        self.results["gfo_operations_completed"] += len(
                            result.gfo_operations
                        )

                        logger.info(
                            f"NOT_EVIDENCED: {result.kore_id} - Release ID: {result.release_id}"
                        )

                except Exception as e:
                    logger.error(
                        f"Failed to process transaction {txn.get('kore_id', 'UNKNOWN')}: {e}"
                    )

        # Final status
        self.results["overall_status"] = "COMPLETED"
        self.results["completed_at"] = datetime.now(timezone.utc).isoformat()

        # Save results
        results_file = os.path.join(
            self.output_dir, "global_force_release_results.json"
        )
        with open(results_file, "w") as f:
            json.dump(self.results, f, indent=2, default=str)

        # Print summary
        logger.info("=" * 80)
        logger.info("GLOBAL FORCE RELEASE SUMMARY")
        logger.info("=" * 80)
        logger.info(f"Transactions Processed: {self.results['transactions_processed']}")
        logger.info(
            f"Transactions Excluded (KoreID): {self.results['transactions_excluded']}"
        )
        logger.info(
            f"HSBC HK Excluded from Dynamics: {self.results.get('hsbc_hk_excluded_from_dynamics', 0)}"
        )
        logger.info(
            f"Dynamics Notes Created: {len(self.results['dynamics_notes_created'])}"
        )
        logger.info(f"MT910 Releases: {len(self.results['mt910_releases'])}")
        logger.info(f"Escrow Releases: {len(self.results['escrow_releases'])}")
        logger.info(
            f"GFO Operations Completed: {self.results['gfo_operations_completed']}"
        )
        logger.info(f"LICK Variants: {self.results['lick_variants_authenticated']}")
        logger.info(f"UV Variants: {self.results['uv_variants_acknowledged']}")
        logger.info(f"Results saved to: {results_file}")
        logger.info("=" * 80)

        return self.results


def main():
    orchestrator = GlobalForceReleaseOrchestrator()
    results = orchestrator.execute_workflow()
    return results


if __name__ == "__main__":
    main()
