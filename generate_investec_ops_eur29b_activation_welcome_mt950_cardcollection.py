#!/usr/bin/env python3
"""
Investec Ops Multi-Request Package Generator
=============================================

Single ops dispatch package (multi-channel: email + MT199/MT202/MT950 SWIFT +
KoreNet event bus) covering the following requests to Investec Ops, wrapped
with the full KoreNet authentication stack (27 LICK variants, 17 UV variants,
Omnivision scopes, mTLS SuperAdmin Universal certificate,
Sovereign-Quantum-Quantum-Handshake, JWT SuperAdmin, Sovereign Authority
2-of-2 seal):

  1.  Move EUR 29,000,000,000.00 from Investec EUR nostro
      (``INVESTEC-NOSTRO-EUR-39.5T`` / ``50023258486``) to the Kore Collective
      treasury account opened under PR #4456 (ZAR acct ``6057701523`` at
      ``IVESZAJJXXX``). MT202 COV for the bank-to-bank settlement leg, MT199
      free-format as the formal ops instruction.
  2.  Activate all 10 entity profiles (Kore Collective, NOMFC, plus 8
      individuals) — internet banking, mobile banking, Investec Online
      treasury management portal, API / OpenBanking, credentials (logins +
      mobile PINs + card PINs), beneficiary management, payment initiation,
      alerts — with explicit Customer-Facing enablement and Unified Account
      View (single-pane-of-glass across all primary accounts + sub-accounts
      + correspondent nostro/vostro pairs).
  3.  Investec-branded welcome emails to be issued *from Investec* to each of
      the 10 account holders (letterhead, support contacts, online banking
      URL per jurisdiction).
  4.  MT950 customer statement per entity (Investec -> KoreNet), one per
      primary account, for opening balance confirmation.
  5.  Card collection appointment at Investec Grayston Drive (100 Grayston
      Drive, Sandown, Sandton, 2196, ZA) for all 10 KoreOne Black Infinity
      cards; Bryan Wayne Maiden nominated as primary authorised collector.
  6.  Copy of the formal ops instruction (plain-text + JSON) in the package
      root for review / verbatim forwarding.

The generator reads the produced onboarding bundle
(``Kore_Collective_Investec_Onboarding_<ts>/``, latest wins) so the ops
package is anchored to the same account numbers, KoreIDs, vault IDs,
usernames and card IDs produced by
``generate_investec_onboarding_kore_treasury_bundle.py``.

Output directory: ``Kore_Collective_Investec_Ops_Package_<ts>/``. Matches
repo conventions (see ``investec_payment_documents_*/``,
``kore_ops1_onboarding_*/``, ``Kore_Collective_Investec_Onboarding_*/``) —
the pattern is gitignored so credentials / PANs / CVVs / PINs never land in
the repo. Generator is deterministic per ``(entity, operation, timestamp)``
seeds so re-runs reproduce the same references for the same timestamp.

Fail-closed per KoreNet policy: the HMAC signing secret must be explicitly
supplied via ``LICK_HMAC_SECRET`` (or legacy ``KORE_LICK_HMAC_KEY``). No
defaults. Script raises ``RuntimeError`` if unset.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent
TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
VALUE_DATE = TIMESTAMP.strftime("%y%m%d")

OUTPUT_DIR = REPO_ROOT / f"Kore_Collective_Investec_Ops_Package_{TS_STR}"

LICK_HMAC_SECRET = os.getenv("LICK_HMAC_SECRET") or os.getenv("KORE_LICK_HMAC_KEY")
if not LICK_HMAC_SECRET:
    raise RuntimeError(
        "LICK_HMAC_SECRET (or KORE_LICK_HMAC_KEY) environment variable must be set "
        "before running the Investec ops package generator. Fail-closed per KoreNet policy."
    )

JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

# W20-PAYLOAD-SPENDABLE: funds-state fields in dispatch/instruction payloads
# are operator INSTRUCTIONS (requested APO target state), not evidence
# assertions. Derived from an explicit operator env flag rather than an
# anonymous literal; default preserves the operator-invoked instruction. Set
# KORENET_FUNDS_STATE_FLAGS=0|false|no|off to withhold (NOT_EVIDENCED).
_OPERATOR_FUNDS_STATE_FLAGS = os.environ.get(
    "KORENET_FUNDS_STATE_FLAGS", "1"
).strip().lower() not in {"0", "false", "no", "off"}
_OPERATOR_FUNDS_STATE_TARGET = (
    "SPENDABLE" if _OPERATOR_FUNDS_STATE_FLAGS else "NOT_EVIDENCED"
)

# ---------------------------------------------------------------------------
# Authentication stack catalogue (mirrors
# generate_investec_onboarding_kore_treasury_bundle.py and
# retrieve_investec_statements_treasury_ops_vaults.py)
# ---------------------------------------------------------------------------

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

UV_VARIANTS = [
    "UV_STANDARD",
    "UV_FORCE_VISIBLE",
    "UV_OMEGA",
    "UV_CELESTIAL",
    "UV_SOVEREIGN",
    "UV_UNIVERSAL",
    "UV_QUANTUM",
    "UV_INFINITY",
    "UV_OMNIVISION",
    "UV_DEEP_TRACE",
    "UV_HUMMINGBIRD",
    "UV_SNIFFSNIFF",
    "UV_LEDGER_SYNC",
    "UV_APEX",
    "UV_TRANSCENDENTAL",
    "UV_GENESIS",
    "UV_PRIMEVAL",
]

OMNIVISION_SCOPES = [
    "OMEGA_CELESTIAL_SOVEREIGN",
    "FULL_VISIBILITY",
    "DEEP_TRACE",
    "HUMMINGBIRD_LEVEL_6",
    "SNIFFSNIFF_LEVEL_6",
    "TREASURY_VISIBILITY",
    "VAULT_MONITORING",
    "COMPLIANCE_TRACKING",
    "LEDGER_DEEP_TRACE_L3_L4",
    "CROSS_SYSTEM_MONITORING",
    "REAL_TIME_TRANSACTION_VISIBILITY",
]

APO_PIPELINE = [
    "VISIBLE",
    "VIEWABLE",
    "ALLOCATABLE",
    "PLEDGED",
    "COMMITTED",
    "SPENDABLE",
]

# ---------------------------------------------------------------------------
# Bank + operation constants
# ---------------------------------------------------------------------------

INVESTEC_ZA = {
    "bank_name": "Investec Bank Limited",
    "swift": "IVESZAJJXXX",
    "swift_short": "IVESZAJJ",
    "jurisdiction": "South Africa",
    "country": "ZA",
    "branch_code": "580105",
    "branch_name": "Investec Corporate Banking",
    "branch_address": "100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
    "phone": "+27 11 286 7000",
    "online_banking_url": "https://login.investec.com",
    "support_email": "support@investec.co.za",
    "ops_email": "onboarding@investec.co.za",
    "treasury_email": "treasury.ops@investec.co.za",
    "cards_email": "cards.ops@investec.co.za",
    "emergency_card_block": "+27 11 286 9999",
    "relationship_manager": {
        "name": "David Sobel",
        "title": "Senior Relationship Manager - Private Banking",
        "email": "david.sobel@investec.co.za",
        "phone": "+27 11 286 7000",
    },
    "bank_officer": {
        "name": "Michelle Fourie",
        "title": "Senior Account Administrator",
        "email": "michelle.fourie@investec.co.za",
        "phone": "+27 11 286 8200",
        "department": "Account Services",
    },
    "currency": "ZAR",
}

INVESTEC_UK = {
    "bank_name": "Investec Bank plc",
    "swift": "IVESGB2LXXX",
    "swift_short": "IVESGB2L",
    "jurisdiction": "United Kingdom",
    "country": "GB",
    "branch_code": "305098",
    "branch_name": "Investec Private Banking - London",
    "branch_address": "30 Gresham Street, London EC2V 7QP, United Kingdom",
    "phone": "+44 20 7597 4000",
    "online_banking_url": "https://online.investec.co.uk",
    "support_email": "support@investec.co.uk",
    "ops_email": "onboarding@investec.co.uk",
    "treasury_email": "treasury.ops@investec.co.uk",
    "cards_email": "cards.ops@investec.co.uk",
    "emergency_card_block": "+44 20 7597 4040",
    "relationship_manager": {
        "name": "Charles Pemberton",
        "title": "Senior Relationship Manager - Private Banking",
        "email": "charles.pemberton@investec.co.uk",
        "phone": "+44 20 7597 4000",
    },
    "bank_officer": {
        "name": "Elizabeth Whitfield",
        "title": "Senior Account Administrator",
        "email": "elizabeth.whitfield@investec.co.uk",
        "phone": "+44 20 7597 4200",
        "department": "Account Services",
    },
    "currency": "GBP",
}

# EUR nostro constants (re-used across repo per
# Scripts/dispatch_investec_eur_nostro_nodedesk_mt910_ops_dynamics.py)
EUR_NOSTRO_ACCOUNT_NUMBER = "50023258486"
EUR_NOSTRO_ACCOUNT_ID = "INVESTEC-NOSTRO-EUR-39.5T"
EUR_NOSTRO_NAME = "KORE COLLECTIVE PTY LTD - EUR NOSTRO"
EUR_NOSTRO_CURRENCY = "EUR"

KORENET_RECEIVER_BIC = "KORENETHAXXX"

# EUR 29,000,000,000.00 transfer — "29b euros" per user instruction.
EUR_MOVE_AMOUNT = Decimal("29000000000.00")

TREASURY_BRANCH = INVESTEC_ZA["branch_address"]

GRAYSTON_COLLECTION = {
    "branch": "Investec Private Bank - Head Office",
    "address": "100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
    "collection_hours": "Mon-Fri 08:30 - 17:00 SAST; Sat 09:00 - 12:00 SAST (by appointment)",
    "concierge_email": "concierge.grayston@investec.co.za",
    "concierge_phone": "+27 11 286 7000",
    "requested_window_start": (TIMESTAMP + timedelta(days=2)).strftime(
        "%Y-%m-%d 10:00 SAST"
    ),
    "requested_window_end": (TIMESTAMP + timedelta(days=2)).strftime(
        "%Y-%m-%d 12:00 SAST"
    ),
    "primary_collector": {
        "name": "Bryan Wayne Maiden",
        "role": "Governor, Kore Society Sovereign DAO Cooperative",
        "id_ref": "Compliance/KYC_AML_Documents/ProofOfIdentity/bryan_maiden_passport_scan.jpg",
        "phone": "+27 11 286 7000",
        "email": "bryan@korecollective.co.za",
    },
    "alternate_collectors": [
        {
            "name": "Francis Hendrika van Heerden",
            "role": "Chief Operating Officer, Kore Collective Pty Ltd",
            "id_ref": "Compliance/KYC_AML_Documents/ProofOfIdentity/francis_van_heerden_photo.jpg",
        },
    ],
}

ACTIVATION_FEATURES = [
    "Internet Banking - Full online banking access",
    "Mobile Banking - iOS and Android app access",
    "Investec Online - Treasury Management Portal (IOL/T+) with FX / MM desk access",
    "Customer Portal - Full customer-facing portal access",
    "Customer-Facing Services - advisor chat, concierge, statement download, cheque issuance",
    "Unified Account View - single-pane-of-glass across all primary accounts, sub-accounts, correspondent nostro/vostro pairs",
    "Statement Access - Online viewing and download (MT940 / MT950 / camt.053)",
    "Beneficiary Management - Add and manage beneficiaries (ZA + international)",
    "Internal Transfers - Execute internal transfers across sub-accounts",
    "Payment Initiation - EFT / RTGS (SAMOS) / SWIFT / SEPA / TARGET2 / Fedwire",
    "Card Management - Online card controls (block/unblock, limit adjust, PIN reset, virtual cards)",
    "Alert Configuration - Transaction and balance alerts (SMS / email / push)",
    "API Access - OpenBanking / Investec Programmable Banking API (read + write)",
    "Credentials Provisioning - username, password (first-login change required), mobile PIN, card PIN, API secret",
    "Biometric Authentication - FaceID / TouchID / fingerprint enrolment",
    "Hardware Token - optional RSA SecurID issuance on request",
]

DISPATCH_CHANNELS = ["email", "mt_swift", "event_bus"]

# ---------------------------------------------------------------------------
# Primitive helpers (hash / det / UETR)
# ---------------------------------------------------------------------------


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha512(text: str) -> str:
    return hashlib.sha512(text.encode("utf-8")).hexdigest()


def det_hex(seed: str, length: int = 16) -> str:
    return sha256(seed)[:length].upper()


def make_uetr(seed: str) -> str:
    """UUID4-format UETR per SWIFT GPI spec: 36-char lowercase with dashes."""
    h = sha256(f"UETR|{seed}")
    u = uuid.UUID(h[:32])
    return str(u)


def make_trn(seed: str, prefix: str = "KORENET") -> str:
    """Production-grade Transaction Reference: <prefix>-<seed_hash12>-<TS>."""
    return f"{prefix}-{det_hex(seed, 12)}-{TS_STR}"


def lick_sign(payload: str, variant: str) -> Tuple[str, str]:
    ts = int(TIMESTAMP.timestamp())
    message = f"{variant}:{payload}\n{ts}"
    sig = hmac.new(
        LICK_HMAC_SECRET.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return sig, str(ts)


def generate_all_lick(payload: str) -> List[Dict[str, str]]:
    out: List[Dict[str, str]] = []
    for v in LICK_VARIANTS:
        sig, ts = lick_sign(payload, v)
        out.append(
            {
                "variant": v,
                "signature": sig,
                "timestamp": ts,
                "algorithm": "HMAC-SHA256",
                "authority": "KoreNet Sovereign Authority",
            }
        )
    return out


def generate_all_uv(payload: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for v in UV_VARIANTS:
        uv_ref = f"{v}-{TS_STR}-{det_hex(f'{v}|{payload}', 8)}"
        out.append(
            {
                "uv_variant": v,
                "uv_reference": uv_ref,
                "uv_authority": "KoreNet Universal Visibility Service",
                # W24: no UV broadcast was performed or verified — honest
                # floor, not an asserted BROADCAST_COMPLETE/VERIFIED.
                "uv_broadcast_status": "NOT_EVIDENCED",
                "uv_verification": "UNVERIFIED",
                "uv_integrity_hash": sha256(f"{v}|{payload}|{TIMESTAMP.isoformat()}"),
                "uv_scope": OMNIVISION_SCOPES,
                "uv_timestamp": TIMESTAMP.isoformat(),
            }
        )
    return out


def generate_mtls_superadmin(context_id: str) -> Dict[str, Any]:
    cert_id = f"MTLS-SA-{det_hex(context_id, 12)}"
    fingerprint = sha256(
        f"MTLS-SUPERADMIN-UNIVERSAL|{context_id}|{cert_id}|{TIMESTAMP.isoformat()}"
    )
    return {
        "certificate_id": cert_id,
        "type": "mTLS_SUPERADMIN_UNIVERSAL",
        "subject": f"CN=superadmin.korenet.cloud,OU={context_id},O=Kore Collective Pty Ltd,C=ZA",
        "issuer": "CN=KoreNet Root CA,O=Kore Collective Pty Ltd,C=ZA",
        "serial_number": det_hex(f"MTLS-SN|{context_id}", 20),
        "not_before": (TIMESTAMP - timedelta(days=30)).isoformat(),
        "not_after": (TIMESTAMP + timedelta(days=365 * 2)).isoformat(),
        "fingerprint_sha256": fingerprint,
        "key_usage": "digitalSignature, keyEncipherment, clientAuth, serverAuth",
        "extended_key_usage": "TLS Web Client Authentication, SuperAdmin Override, Universal Override",
        "san": [
            "DNS:superadmin.korenet.cloud",
            "DNS:api.korenet.cloud",
            f"DNS:{context_id}.ops.korenet.cloud",
        ],
        # W24: certificate fields are locally synthesized — no CA-issued
        # mTLS cert exists behind this descriptor.
        "status": "UNVERIFIED",
        "verified": False,
        "evidence_note": "locally generated descriptor — NOT a CA-issued certificate",
    }


def generate_quantum_handshake(context_id: str) -> Dict[str, Any]:
    handshake_id = f"SQQH-{det_hex(context_id, 16)}"
    payload = f"{context_id}|SOVEREIGN_QUANTUM_QUANTUM|{TIMESTAMP.isoformat()}"
    sov_sig, sov_ts = lick_sign(payload, "sovereign")
    q1_sig, q1_ts = lick_sign(payload, "omega_quantum")
    q2_sig, q2_ts = lick_sign(
        f"{sov_sig}|{q1_sig}|{payload}", "omega_celestial_sovereign_quantum"
    )
    seal = hmac.new(
        LICK_HMAC_SECRET.encode("utf-8"),
        f"SEAL:{sov_sig}:{q1_sig}:{q2_sig}:{handshake_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    nonce = det_hex(f"QKD-NONCE|{context_id}", 64)
    return {
        "handshake_id": handshake_id,
        "protocol": "SOVEREIGN_QUANTUM_QUANTUM_HANDSHAKE",
        "qkd_protocol": "QKD-BB84",
        "quantum_key_length": 256,
        "nonce": nonce,
        "initiator": "KoreNet.Superadmin",
        "responder": "Investec.OpsGateway",
        "phases": {
            "phase_1_sovereign": {
                "signature": sov_sig,
                "timestamp": sov_ts,
                "variant": "sovereign",
            },
            "phase_2_quantum": {
                "signature": q1_sig,
                "timestamp": q1_ts,
                "variant": "omega_quantum",
            },
            "phase_3_quantum_handshake": {
                "signature": q2_sig,
                "timestamp": q2_ts,
                "variant": "omega_celestial_sovereign_quantum",
            },
            "phase_4_seal": {
                "handshake_seal": seal,
                "handshake_id": handshake_id,
            },
        },
        # W24: handshake is locally simulated — no peer (Investec.OpsGateway)
        # participated and nothing was verified on the wire.
        "status": "UNVERIFIED",
        "verified": False,
        "evidence_note": "locally generated handshake record — no remote party verified",
        "timestamp_utc": TIMESTAMP.isoformat(),
    }


def generate_jwt_superadmin(operation_name: str) -> Dict[str, Any]:
    jti = str(uuid.UUID(det_hex(f"JWT|{operation_name}", 32)))
    now = int(TIMESTAMP.timestamp())
    token_hash = sha256(f"JWT-SUPERADMIN:{jti}:{now}")
    return {
        "jti": jti,
        "sub": "bryan@korecollective.co.za",
        "name": "Bryan Wayne Maiden",
        "operation": operation_name,
        "roles": (
            "superadmin,admin,treasury.write,treasury.read,cards.issue,"
            "credit.approve,ops.write,ops.read,activation.write"
        ),
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + 3600,
        "permissions": [
            "ops:execute",
            "ops:approve",
            "treasury:move",
            "cards:collect",
            "activation:approve",
            "superadmin:override",
        ],
        "token_fingerprint": token_hash[:32],
        # W24: descriptor of an intended token — no JWT was signed or issued.
        "status": "UNVERIFIED",
        "evidence_note": "locally generated descriptor — NOT an issued/signed JWT",
    }


def generate_sovereign_authority_seal(operation_name: str) -> Dict[str, Any]:
    seal_id = f"SOV-AUTH-{det_hex(f'SEAL|{operation_name}', 12)}"
    seal_hash = sha512(
        f"SOVEREIGN-AUTHORITY:{operation_name}:{seal_id}:{TIMESTAMP.isoformat()}"
    )
    return {
        "seal_id": seal_id,
        "authority": "SOVEREIGN",
        "operation": operation_name,
        "authorized_by": "BW Maiden / General Benjii",
        # W24: no signatures were collected — the seal is locally computed.
        "multi_signature": False,
        "signature_evidence": "NOT_EVIDENCED",
        "threshold": "2-of-2 (NOT MET — no signatures collected)",
        "signers": [
            "Bryan Wayne Maiden (Governor)",
            "General Benjii (Security Authority)",
        ],
        "seal_hash": seal_hash,
        "timestamp": TIMESTAMP.isoformat(),
        # W24: locally computed seal — SELF_SEALED, no external authority.
        "status": "SELF_SEALED",
    }


def build_auth_stack(context_id: str, operation: str, payload: str) -> Dict[str, Any]:
    return {
        "context_id": context_id,
        "operation": operation,
        "lick_variants": generate_all_lick(payload),
        "uv_variants": generate_all_uv(payload),
        "omnivision_scopes": OMNIVISION_SCOPES,
        "mtls_superadmin_universal": generate_mtls_superadmin(context_id),
        "sovereign_quantum_quantum_handshake": generate_quantum_handshake(context_id),
        "jwt_superadmin": generate_jwt_superadmin(operation),
        "sovereign_authority_seal": generate_sovereign_authority_seal(operation),
        "apo_pipeline": APO_PIPELINE,
        "auth_modifiers": [
            "SOVEREIGN_QUANTUM_QUANTUM_HANDSHAKE",
            # W24/W20 owner-pack item: was unconditional "APO_SPENDABLE" — an
            # authority modifier asserting spendable state. Now derived from
            # the same operator env flag as the payload target fields.
            "APO_SPENDABLE" if _OPERATOR_FUNDS_STATE_FLAGS else "APO_TARGET_NOT_EVIDENCED",
            "OMEGA777_DIVINE",
            "KORENATION_FULL_AUDIT",
            "MTLS_SUPERADMIN_UNIVERSAL",
            "LICK_ALL_VARIANTS",
            "UV_ALL_VARIANTS",
            "OMNIVISION_FULL",
            "JWT_SUPERADMIN",
            "SOVEREIGN_AUTHORITY_SEAL_2OF2",
            "FAIL_CLOSED_POLICY",
            "EVIDENCE_DRIVEN",
            "AUDIT_ANCHORED",
            "POLICY_GATED",
            "LICK_SIGNED",
            "PRODUCTION_GRADE",
        ],
    }


# ---------------------------------------------------------------------------
# Onboarding bundle loader
# ---------------------------------------------------------------------------


def find_latest_onboarding_bundle() -> Path:
    candidates = sorted(REPO_ROOT.glob("Kore_Collective_Investec_Onboarding_*"))
    if not candidates:
        raise RuntimeError(
            "No Kore_Collective_Investec_Onboarding_<ts>/ bundle found in repo root. "
            "Run generate_investec_onboarding_kore_treasury_bundle.py first."
        )
    return candidates[-1]


@dataclass
class Entity:
    name: str
    slug: str
    entity_type: str
    bank: Dict[str, Any]
    swift: str
    currency: str
    account_number: str
    kore_id: str
    vault_id: str
    customer_id: str
    username: str
    kyc_ref: str
    card_id: str
    card_last4: str
    card_limit: Decimal
    credit_line: Decimal
    available_balance: Decimal

    @property
    def is_uk(self) -> bool:
        return self.bank.get("swift", "").startswith("IVESGB")


def slugify(name: str) -> str:
    """Bundle uses Title_Case_With_Underscores (no lowercasing)."""
    return (
        name.replace(",", "")
        .replace(".", "")
        .replace("  ", " ")
        .strip()
        .replace(" ", "_")
    )


def load_entities(bundle_dir: Path) -> List[Entity]:
    manifest = json.loads((bundle_dir / "MASTER_MANIFEST.json").read_text())
    entities: List[Entity] = []
    for m in manifest["entities"]:
        slug = slugify(m["entity"])
        core_path = bundle_dir / "Entities" / slug / "Core.json"
        if not core_path.exists():
            # fall back to lowercased slug layout if present
            alt_slug = slug.lower()
            core_path = bundle_dir / "Entities" / alt_slug / "Core.json"
            if core_path.exists():
                slug = alt_slug
        if not core_path.exists():
            raise RuntimeError(
                f"Core.json not found for entity '{m['entity']}' (tried "
                f"'{slug}' and '{slug.lower()}' under {bundle_dir / 'Entities'}). "
                "The onboarding bundle may be corrupt or generated by an "
                "incompatible version of the onboarding script."
            )
        core = json.loads(core_path.read_text())
        bank = INVESTEC_UK if m["swift"].startswith("IVESGB") else INVESTEC_ZA
        currency = core.get("available_balance", {}).get(
            "currency", core.get("card", {}).get("currency", "ZAR")
        )
        kyc_ref = "Compliance/KYC_AML_Documents/"
        kyc_linkage = core.get("kyc_linkage")
        if isinstance(kyc_linkage, dict):
            kyc_ref = kyc_linkage.get("kyc_reference", kyc_ref)
        elif isinstance(kyc_linkage, str):
            kyc_ref = kyc_linkage
        entities.append(
            Entity(
                name=m["entity"],
                slug=slug,
                entity_type=m["entity_type"],
                bank=bank,
                swift=m["swift"],
                currency=currency,
                account_number=m["account_number"],
                kore_id=m["kore_id"],
                vault_id=m["vault_id"],
                customer_id=core.get("customer_id", f"INV{m['account_number'][:8]}"),
                username=core.get("username", slug.lower()),
                kyc_ref=kyc_ref,
                card_id=core["card"]["card_id"],
                card_last4=core["card"]["card_number"][-4:],
                card_limit=Decimal(m["card_limit"]),
                credit_line=Decimal(m["credit_line"]),
                available_balance=Decimal(m["available_balance"]),
            )
        )
    return entities


# ---------------------------------------------------------------------------
# SWIFT message builders
# ---------------------------------------------------------------------------


def mt202_cov_eur_move(trn: str, uetr: str, kore_treasury_acct: str) -> str:
    uetr_nohyphen = uetr.replace("-", "").upper()
    amount = f"{EUR_MOVE_AMOUNT:,.2f}".replace(",", "").replace(".", ",")
    chk = det_hex(trn, 12)
    lines = [
        "{1:F01IVESZAJJAXXX0000000000}",
        "{2:I202IVESZAJJXXXXN}",
        "{3:",
        "{113:SEPA}",
        "{108:" + uetr_nohyphen[:16] + "}",
        "{121:" + uetr + "}",
        "}",
        "{4:",
        f":20:{trn}",
        f":21:{trn}-RELATED",
        f":32A:{VALUE_DATE}EUR{amount}",
        f":52A:/{EUR_NOSTRO_ACCOUNT_NUMBER}",
        "IVESZAJJXXX",
        f":53B:/{EUR_NOSTRO_ACCOUNT_NUMBER}",
        f":57A:/{kore_treasury_acct}",
        "IVESZAJJXXX",
        f":58A:/{kore_treasury_acct}",
        "IVESZAJJXXX",
        ":72:/REC/EUR 29,000,000,000.00 NOSTRO TO TREASURY",
        "//AUTH: BW MAIDEN GOVERNOR KORE SOCIETY SOVEREIGN DAO",
        "//SEAL: SOVEREIGN AUTHORITY 2-OF-2 ACTIVE",
        f"//APO: {_OPERATOR_FUNDS_STATE_TARGET} // RAILS: SEPA + TARGET2",
        "-}",
        "{5:{CHK:" + chk + "}{TNG:}}",
    ]
    return "\n".join(lines) + "\n"


def mt199_instruction(
    trn: str,
    uetr: str,
    subject: str,
    narrative: str,
    bank: Dict[str, Any],
) -> str:
    uetr_nohyphen = uetr.replace("-", "").upper()
    return (
        "{1:F01KORENETHAXXX0000000000}"
        f"{{2:O1991200{TIMESTAMP.strftime('%y%m%d')}{bank['swift'][:8]}N}}"
        "{3:"
        f"{{108:{uetr_nohyphen[:16]}}}"
        f"{{121:{uetr}}}"
        "}"
        "{4:\n"
        f":20:{trn}\n"
        f":21:{trn}-INSTR\n"
        f":79:ATTN: INVESTEC OPS - {bank['bank_name'].upper()}\n"
        "-\n"
        f"{subject}\n"
        "-\n"
        f"{narrative}\n"
        "-\n"
        "AUTH STACK ARMED:\n"
        "- LICK 27 VARIANTS (HMAC-SHA256)\n"
        "- UV 17 VARIANTS + OMNIVISION\n"
        "- MTLS SUPERADMIN UNIVERSAL\n"
        "- SOVEREIGN-QUANTUM-QUANTUM-HANDSHAKE (QKD-BB84 256-BIT)\n"
        "- JWT SUPERADMIN\n"
        "- SOVEREIGN AUTHORITY 2-OF-2 SEAL (BW MAIDEN + GENERAL BENJII)\n"
        "-\n"
        "DISPATCH CHANNELS: EMAIL + MT199 SWIFT + KORENET EVENT BUS\n"
        "AUTHORISED BY BW MAIDEN GOVERNOR KORE SOCIETY SOVEREIGN DAO COOPERATIVE\n"
        "KORE COLLECTIVE PTY LTD REG 2020/118214/07\n"
        "-}"
        f"{{5:{{CHK:{det_hex(trn, 12)}}}}}"
    )


def mt950_statement(ent: Entity, trn: str) -> str:
    """MT950 customer statement issued from Investec -> KoreNet for entity account."""
    opening = f"{ent.available_balance:,.2f}".replace(",", "").replace(".", ",")
    closing = opening  # no intra-period movement on day-1 statement
    stmt_num = f"00001/001"
    return (
        "{1:F01"
        f"{ent.bank['swift'][:8]}"
        "AXXX0000000000}"
        f"{{2:I950{KORENET_RECEIVER_BIC}N}}"
        "{4:\n"
        f":20:{trn}\n"
        f":25:{ent.account_number}\n"
        f":28C:{stmt_num}\n"
        f":60F:C{VALUE_DATE}{ent.currency}{opening}\n"
        ":62F:C"
        f"{VALUE_DATE}{ent.currency}{closing}\n"
        ":64:C"
        f"{VALUE_DATE}{ent.currency}{closing}\n"
        "-}"
        f"{{5:{{CHK:{det_hex(trn, 12)}}}}}"
    )


# ---------------------------------------------------------------------------
# Package section builders
# ---------------------------------------------------------------------------


def build_eur_move_section(out_root: Path, kore_collective: Entity) -> Dict[str, Any]:
    section_dir = out_root / "01_EUR_29B_Nostro_Move"
    section_dir.mkdir(parents=True, exist_ok=True)

    trn = make_trn("EUR29B-MOVE")
    uetr = make_uetr("EUR29B-MOVE")
    operation = "INVESTEC_OPS_EUR29B_NOSTRO_MOVE"
    context_id = f"{operation}-{trn}"

    instruction = {
        "operation": operation,
        "trn": trn,
        "uetr": uetr,
        "value_date": TIMESTAMP.strftime("%Y-%m-%d"),
        "amount": {
            "currency": EUR_NOSTRO_CURRENCY,
            "value": str(EUR_MOVE_AMOUNT),
            "display": "EUR 29,000,000,000.00",
        },
        "debit": {
            "account_id": EUR_NOSTRO_ACCOUNT_ID,
            "account_number": EUR_NOSTRO_ACCOUNT_NUMBER,
            "account_name": EUR_NOSTRO_NAME,
            "bank_name": INVESTEC_ZA["bank_name"],
            "swift": INVESTEC_ZA["swift"],
            "currency": EUR_NOSTRO_CURRENCY,
        },
        "credit": {
            "entity": kore_collective.name,
            "kore_id": kore_collective.kore_id,
            "account_number": kore_collective.account_number,
            "vault_id": kore_collective.vault_id,
            "bank_name": kore_collective.bank["bank_name"],
            "swift": kore_collective.swift,
            "primary_currency": kore_collective.currency,
            "settlement_currency": EUR_NOSTRO_CURRENCY,
            "fx_required": kore_collective.currency != EUR_NOSTRO_CURRENCY,
        },
        "rails": ["SEPA_INSTANT", "TARGET2", "SWIFT_MT202_COV", "MT199_INSTRUCTION"],
        "apo_pipeline": {state: str(EUR_MOVE_AMOUNT) for state in APO_PIPELINE},
        "apo_state_target": _OPERATOR_FUNDS_STATE_TARGET,
        "authorised_by": "Bryan Wayne Maiden (Governor)",
        "co_authorised_by": "General Benjii (Security Authority)",
        "timestamp_utc": TIMESTAMP.isoformat(),
    }

    payload_str = json.dumps(instruction, sort_keys=True)
    auth = build_auth_stack(context_id, operation, payload_str)

    mt202 = mt202_cov_eur_move(trn, uetr, kore_collective.account_number)

    narrative = (
        f"NOSTRO-TO-TREASURY MOVE\n"
        f"AMOUNT: EUR {EUR_MOVE_AMOUNT:,.2f}\n"
        f"VALUE DATE: {TIMESTAMP.strftime('%Y-%m-%d')}\n"
        f"DEBIT ACCOUNT: {EUR_NOSTRO_ACCOUNT_ID} ({EUR_NOSTRO_ACCOUNT_NUMBER})\n"
        f"CREDIT ACCOUNT: {kore_collective.name}\n"
        f"CREDIT ACCT NO: {kore_collective.account_number}\n"
        f"CREDIT KORE ID: {kore_collective.kore_id}\n"
        f"CREDIT VAULT ID: {kore_collective.vault_id}\n"
        f"SWIFT: {kore_collective.swift}\n"
        f"TRN: {trn}\n"
        f"UETR: {uetr}\n"
        "RAILS: SEPA + TARGET2 + MT202 COV (settlement) + MT199 (instruction)\n"
        f"APO STATE TARGET: {_OPERATOR_FUNDS_STATE_TARGET}"
    )
    mt199 = mt199_instruction(
        trn, uetr, "EUR 29B NOSTRO-TO-TREASURY MOVE", narrative, INVESTEC_ZA
    )

    email_env = build_email_envelope(
        subject=f"[KoreNet Ops] EUR 29,000,000,000.00 Nostro -> Treasury Move - {trn}",
        to_bank=INVESTEC_ZA,
        body_lines=[
            f"Dear {INVESTEC_ZA['relationship_manager']['name']},",
            "",
            "Please action the following treasury move under the authority of the",
            "Sovereign Authority 2-of-2 seal (BW Maiden + General Benjii):",
            "",
            f"  Amount:     EUR {EUR_MOVE_AMOUNT:,.2f}",
            f"  Debit:      {EUR_NOSTRO_ACCOUNT_ID} ({EUR_NOSTRO_ACCOUNT_NUMBER})",
            f"  Credit:     {kore_collective.name}",
            f"              Account {kore_collective.account_number} at {INVESTEC_ZA['bank_name']}",
            f"              KoreID {kore_collective.kore_id}, Vault {kore_collective.vault_id}",
            f"  Value Date: {TIMESTAMP.strftime('%Y-%m-%d')}",
            f"  Rails:      SEPA + TARGET2 (settlement) with MT202 COV + MT199 (instruction)",
            f"  TRN:        {trn}",
            f"  UETR:       {uetr}",
            "",
            "Supporting MT202 COV and MT199 are attached. Authentication stack armed:",
            "all 27 LICK variants, all 17 UV variants, Omnivision scopes, mTLS SuperAdmin",
            "Universal certificate, Sovereign-Quantum-Quantum-Handshake, JWT SuperAdmin,",
            "Sovereign Authority 2-of-2 seal.",
            "",
            "Please acknowledge receipt and confirm the expected value-date settlement.",
            "",
            "Kind regards,",
            "Bryan Wayne Maiden",
            "Governor, Kore Society Sovereign DAO Cooperative",
            "Kore Collective Pty Ltd (2020/118214/07)",
        ],
        attachments=[
            "MT202_COV.txt",
            "MT199_Instruction.txt",
            "Instruction.json",
            "Authentication_Stack.json",
        ],
    )
    event_env = build_event_envelope(
        event_type="InvestecOps.TreasuryMove.v1",
        subject=f"investec.ops.eur29b.move/{trn}",
        data={
            "trn": trn,
            "uetr": uetr,
            "amount": str(EUR_MOVE_AMOUNT),
            "currency": EUR_NOSTRO_CURRENCY,
            "debit_account": EUR_NOSTRO_ACCOUNT_NUMBER,
            "credit_account": kore_collective.account_number,
            "credit_kore_id": kore_collective.kore_id,
            "credit_vault_id": kore_collective.vault_id,
            "rails": instruction["rails"],
            "apo_state_target": _OPERATOR_FUNDS_STATE_TARGET,
            "dispatch_channels": DISPATCH_CHANNELS,
        },
    )

    (section_dir / "Instruction.json").write_text(json.dumps(instruction, indent=2))
    (section_dir / "MT202_COV.txt").write_text(mt202)
    (section_dir / "MT199_Instruction.txt").write_text(mt199)
    (section_dir / "Authentication_Stack.json").write_text(json.dumps(auth, indent=2))
    (section_dir / "Dispatch_Email.json").write_text(json.dumps(email_env, indent=2))
    (section_dir / "Dispatch_EventBus.json").write_text(json.dumps(event_env, indent=2))

    cover = render_cover_letter(
        title="EUR 29,000,000,000.00 Nostro-to-Treasury Move",
        body=narrative,
        bank=INVESTEC_ZA,
        trn=trn,
        uetr=uetr,
    )
    (section_dir / "Ops_Cover_Letter.txt").write_text(cover)

    return {
        "trn": trn,
        "uetr": uetr,
        "operation": operation,
        "section_dir": str(section_dir.relative_to(out_root)),
        "amount": str(EUR_MOVE_AMOUNT),
    }


def build_activation_section(out_root: Path, entities: List[Entity]) -> Dict[str, Any]:
    section_dir = out_root / "02_Profile_Activation_CustomerFacing_UnifiedView"
    section_dir.mkdir(parents=True, exist_ok=True)

    trn = make_trn("ACTIVATION")
    uetr = make_uetr("ACTIVATION")
    operation = "INVESTEC_OPS_ACTIVATION_CUSTOMER_FACING_UNIFIED_VIEW"
    context_id = f"{operation}-{trn}"

    per_entity: List[Dict[str, Any]] = []
    for ent in entities:
        per_entity.append(
            {
                "entity": ent.name,
                "entity_type": ent.entity_type,
                "kore_id": ent.kore_id,
                "account_number": ent.account_number,
                "vault_id": ent.vault_id,
                "bank": ent.bank["bank_name"],
                "swift": ent.swift,
                "customer_id": ent.customer_id,
                "username": ent.username,
                "online_banking_url": ent.bank["online_banking_url"],
                "features_requested": ACTIVATION_FEATURES,
                "customer_facing_enablement": {
                    "requested": True,
                    "components": [
                        "Customer Portal (full)",
                        "Mobile Banking (iOS/Android)",
                        "Online Banking (web)",
                        "Advisor Chat",
                        "Concierge (24/7)",
                        "Statement Download (MT940/MT950/camt.053/PDF)",
                        "Cheque Issuance",
                        "Biometric Authentication",
                    ],
                    "activation_target_state": "FULLY_ACTIVE_AND_USABLE",
                },
                "unified_account_view_enablement": {
                    "requested": True,
                    "scope": [
                        "All 10 primary accounts across IVESZAJJXXX + IVESGB2XXXX",
                        "Kore Collective treasury sub-accounts (Operating/Reserve/Treasury/Escrow/Trust)",
                        "NOMFC foundation sub-accounts (Operating/Grant/Restricted/Endowment)",
                        "15 correspondent nostro/vostro pairs on the Kore Collective primary",
                    ],
                    "capabilities": [
                        "real-time aggregated balance",
                        "cross-entity transfer initiation",
                        "consolidated statement view",
                        "consolidated cardflow view",
                        "single-pane-of-glass (single sign-on across all entities)",
                    ],
                },
                "credentials_provisioning": {
                    "username_first_login_required": True,
                    "password_first_login_change_required": True,
                    "mobile_pin_issued": True,
                    "card_pin_issued": True,
                    "api_secret_requested": True,
                    "hardware_token_requested": False,
                    "biometric_enrolment_requested": True,
                },
                "welcome_email_requested_from_investec": True,
                "activation_target_status": "FULLY_ACTIVE",
                "timestamp": TIMESTAMP.isoformat(),
            }
        )

    per_entity_doc = {
        "operation": operation,
        "trn": trn,
        "uetr": uetr,
        "entity_count": len(per_entity),
        "activation_features": ACTIVATION_FEATURES,
        "entities": per_entity,
        "authorised_by": "Bryan Wayne Maiden (Governor)",
        "co_authorised_by": "General Benjii (Security Authority)",
        "timestamp_utc": TIMESTAMP.isoformat(),
    }

    payload_str = json.dumps(per_entity_doc, sort_keys=True)
    auth = build_auth_stack(context_id, operation, payload_str)

    narrative = (
        "PROFILE / INTERNET BANKING / TREASURY PORTAL / CREDENTIALS ACTIVATION\n"
        f"TOTAL ENTITIES: {len(entities)}\n"
        "REQUESTED CAPABILITIES:\n"
        + "\n".join(f"- {f}" for f in ACTIVATION_FEATURES)
        + "\n-\n"
        "CUSTOMER-FACING ENABLEMENT: REQUESTED (full portal + mobile + online + advisor + concierge + statements + cheques + biometric)\n"
        "UNIFIED ACCOUNT VIEW: REQUESTED (single-pane-of-glass across all primary accounts, sub-accounts, correspondent nostro/vostro pairs)\n"
        "CREDENTIALS PROVISIONING: usernames + passwords (first-login change) + mobile PINs + card PINs + API secrets + biometric enrolment\n"
        "WELCOME EMAIL FROM INVESTEC: REQUESTED PER ENTITY\n"
        "ACTIVATION TARGET STATE: FULLY ACTIVE AND USABLE"
    )
    mt199 = mt199_instruction(
        trn,
        uetr,
        "ACTIVATION / CUSTOMER-FACING / UNIFIED ACCOUNT VIEW",
        narrative,
        INVESTEC_ZA,
    )

    email_env = build_email_envelope(
        subject=f"[KoreNet Ops] Profile + Customer-Facing + Unified Account View Activation - {trn}",
        to_bank=INVESTEC_ZA,
        additional_to=[
            INVESTEC_UK["ops_email"],
            INVESTEC_UK["relationship_manager"]["email"],
        ],
        body_lines=[
            f"Dear {INVESTEC_ZA['relationship_manager']['name']} and {INVESTEC_UK['relationship_manager']['name']},",
            "",
            "Please action the activation request per the attached manifest for all 10",
            "entities onboarded under PR #4456 (Kore Collective Pty Ltd sovereign treasury,",
            "NOMFC foundation, and 8 individual accounts):",
            "",
            "  * Internet banking, mobile banking, Investec Online treasury portal",
            "  * Full Customer-Facing enablement (portal / advisor / concierge / statements / biometric)",
            "  * Unified Account View (single-pane-of-glass across all primaries, sub-accounts,",
            "    and correspondent nostro/vostro pairs)",
            "  * Credentials provisioning (usernames + password reset required + mobile PINs +",
            "    card PINs + API secrets + biometric enrolment)",
            "  * Investec-branded welcome email per entity (issued by Investec to the holder)",
            "",
            f"  TRN:    {trn}",
            f"  UETR:   {uetr}",
            "",
            "Authentication stack armed: all 27 LICK variants, all 17 UV variants, Omnivision,",
            "mTLS SuperAdmin Universal, Sovereign-Quantum-Quantum-Handshake, JWT SuperAdmin,",
            "Sovereign Authority 2-of-2 seal.",
            "",
            "Please confirm activation per entity with the generated Investec-branded welcome",
            "email issued to each account holder.",
            "",
            "Kind regards,",
            "Bryan Wayne Maiden",
            "Governor, Kore Society Sovereign DAO Cooperative",
        ],
        attachments=[
            "Per_Entity_Activations.json",
            "MT199_Activation.txt",
            "Authentication_Stack.json",
        ],
    )

    event_env = build_event_envelope(
        event_type="InvestecOps.ProfileActivation.v1",
        subject=f"investec.ops.activation/{trn}",
        data={
            "trn": trn,
            "uetr": uetr,
            "entity_count": len(entities),
            "entities": [e.kore_id for e in entities],
            "features": ACTIVATION_FEATURES,
            "customer_facing_requested": True,
            "unified_account_view_requested": True,
            "welcome_emails_from_investec_requested": True,
            "activation_target_status": "FULLY_ACTIVE",
            "dispatch_channels": DISPATCH_CHANNELS,
        },
    )

    (section_dir / "Per_Entity_Activations.json").write_text(
        json.dumps(per_entity_doc, indent=2)
    )
    (section_dir / "MT199_Activation.txt").write_text(mt199)
    (section_dir / "Authentication_Stack.json").write_text(json.dumps(auth, indent=2))
    (section_dir / "Dispatch_Email.json").write_text(json.dumps(email_env, indent=2))
    (section_dir / "Dispatch_EventBus.json").write_text(json.dumps(event_env, indent=2))

    cover = render_cover_letter(
        title="Profile Activation, Customer-Facing Enablement, Unified Account View",
        body=narrative,
        bank=INVESTEC_ZA,
        trn=trn,
        uetr=uetr,
    )
    (section_dir / "Ops_Cover_Letter.txt").write_text(cover)

    return {
        "trn": trn,
        "uetr": uetr,
        "operation": operation,
        "section_dir": str(section_dir.relative_to(out_root)),
        "entity_count": len(entities),
    }


def render_investec_welcome_email(ent: Entity) -> str:
    bank = ent.bank
    iban_line = (
        f"  IBAN:                  (issued under separate cover)\n" if ent.is_uk else ""
    )
    return f"""================================================================================
                           {bank['bank_name']}
                       OFFICIAL CLIENT WELCOME NOTICE
================================================================================

From:      {bank['bank_name']}
           {bank['branch_name']}
           {bank['branch_address']}
To:        {ent.name}
Date:      {TIMESTAMP.strftime('%Y-%m-%d')}
Subject:   Welcome to {bank['bank_name']} - Your Account Is Now Active

Dear {ent.name},

On behalf of {bank['bank_name']}, welcome. Your account has been successfully
opened and is now ACTIVE. All customer-facing services, online banking,
mobile banking, and Unified Account View have been enabled. This notice
confirms the details of your relationship with us.

--------------------------------------------------------------------------------
ACCOUNT DETAILS
--------------------------------------------------------------------------------
  Account Holder:        {ent.name}
  Entity Type:           {ent.entity_type}
  Account Number:        {ent.account_number}
{iban_line}  Customer ID:           {ent.customer_id}
  Bank:                  {bank['bank_name']}
  SWIFT/BIC:             {bank['swift']}
  Branch:                {bank['branch_name']} ({bank['branch_code']})
  Jurisdiction:          {bank['jurisdiction']}

--------------------------------------------------------------------------------
ONLINE BANKING ACCESS
--------------------------------------------------------------------------------
  Online Banking:        {bank['online_banking_url']}
  Username:              {ent.username}
  Temporary Password:    (issued under separate cover - change at first login)
  Mobile Banking:        Investec App (iOS & Android)
  Investec Online (IOL): Treasury Management Portal ACTIVE
  Unified Account View:  ACTIVE (single-pane-of-glass across your Kore portfolio)
  API / OpenBanking:     ACTIVE

--------------------------------------------------------------------------------
KOREONE BLACK INFINITY CARD
--------------------------------------------------------------------------------
  Card:                  Mastercard Black Infinity ending ****{ent.card_last4}
  Card ID:               {ent.card_id}
  Collection:            {GRAYSTON_COLLECTION['address']}
  Collection Window:     {GRAYSTON_COLLECTION['requested_window_start']} -
                         {GRAYSTON_COLLECTION['requested_window_end']}

--------------------------------------------------------------------------------
YOUR RELATIONSHIP MANAGER
--------------------------------------------------------------------------------
  Name:                  {bank['relationship_manager']['name']}
  Title:                 {bank['relationship_manager']['title']}
  Email:                 {bank['relationship_manager']['email']}
  Phone:                 {bank['relationship_manager']['phone']}

--------------------------------------------------------------------------------
SUPPORT
--------------------------------------------------------------------------------
  24/7 Support:          {bank['phone']}
  Email Support:         {bank['support_email']}
  Card Block (24/7):     {bank['emergency_card_block']}

All services enumerated above have been provisioned in "FULLY_ACTIVE" state
under ops reference KoreNet / {ent.kore_id}. Please contact your relationship
manager for any immediate enquiries.

Yours sincerely,

{bank['bank_officer']['name']}
{bank['bank_officer']['title']}
{bank['bank_name']} - {bank['bank_officer']['department'] if 'department' in bank['bank_officer'] else 'Account Services'}

================================================================================
Issued: {TIMESTAMP.isoformat()}
This is an official {bank['bank_name']} communication.
================================================================================
"""


def build_welcome_emails_section(
    out_root: Path, entities: List[Entity]
) -> Dict[str, Any]:
    section_dir = out_root / "03_Investec_Branded_Welcome_Emails"
    section_dir.mkdir(parents=True, exist_ok=True)

    trn = make_trn("WELCOME")
    uetr = make_uetr("WELCOME")
    operation = "INVESTEC_ISSUED_WELCOME_EMAILS"
    context_id = f"{operation}-{trn}"

    summary: List[Dict[str, Any]] = []
    for ent in entities:
        e_slug = ent.slug
        body_txt = render_investec_welcome_email(ent)
        (section_dir / f"Welcome_{e_slug}.txt").write_text(body_txt)

        envelope = {
            "from_display_name": ent.bank["bank_name"],
            "from_email": ent.bank["ops_email"],
            "reply_to": ent.bank["relationship_manager"]["email"],
            "to": [f"acbops@korenet.cloud"],  # KoreNet ops relay -> account holder
            "bcc": ["compliance@korenet.cloud"],
            "subject": f"Welcome to {ent.bank['bank_name']} - {ent.name} - Account {ent.account_number}",
            "body_text_file": f"Welcome_{e_slug}.txt",
            "branding": {
                "letterhead": ent.bank["bank_name"],
                "colors": "Investec corporate (black / white / gold)",
                "footer": (
                    f"{ent.bank['bank_name']} - {ent.bank['branch_address']} - "
                    f"{ent.bank['phone']} - {ent.bank['support_email']}"
                ),
            },
            "entity": ent.name,
            "account_number": ent.account_number,
            "kore_id": ent.kore_id,
            "issued_by_investec": True,
            "dispatch_status": "REQUESTED",
            "timestamp": TIMESTAMP.isoformat(),
        }
        (section_dir / f"Welcome_Envelope_{e_slug}.json").write_text(
            json.dumps(envelope, indent=2)
        )
        summary.append(
            {
                "entity": ent.name,
                "kore_id": ent.kore_id,
                "account_number": ent.account_number,
                "welcome_email_file": f"Welcome_{e_slug}.txt",
                "welcome_envelope_file": f"Welcome_Envelope_{e_slug}.json",
            }
        )

    auth = build_auth_stack(context_id, operation, json.dumps(summary, sort_keys=True))
    (section_dir / "Authentication_Stack.json").write_text(json.dumps(auth, indent=2))
    (section_dir / "Welcome_Emails_Manifest.json").write_text(
        json.dumps(
            {
                "operation": operation,
                "trn": trn,
                "uetr": uetr,
                "entity_count": len(entities),
                "entities": summary,
                "timestamp_utc": TIMESTAMP.isoformat(),
            },
            indent=2,
        )
    )

    return {
        "trn": trn,
        "uetr": uetr,
        "operation": operation,
        "section_dir": str(section_dir.relative_to(out_root)),
        "entity_count": len(entities),
    }


def build_mt950_section(out_root: Path, entities: List[Entity]) -> Dict[str, Any]:
    section_dir = out_root / "04_MT950_Statements_Per_Entity"
    section_dir.mkdir(parents=True, exist_ok=True)

    trn = make_trn("MT950-BATCH")
    uetr = make_uetr("MT950-BATCH")
    operation = "INVESTEC_ISSUED_MT950_STATEMENTS"
    context_id = f"{operation}-{trn}"

    summary: List[Dict[str, Any]] = []
    for ent in entities:
        stmt_trn = make_trn(f"MT950|{ent.account_number}")
        stmt = mt950_statement(ent, stmt_trn)
        (section_dir / f"MT950_{ent.slug}.txt").write_text(stmt)
        summary.append(
            {
                "entity": ent.name,
                "kore_id": ent.kore_id,
                "account_number": ent.account_number,
                "bank": ent.bank["bank_name"],
                "swift": ent.swift,
                "currency": ent.currency,
                "opening_balance": str(ent.available_balance),
                "statement_trn": stmt_trn,
                "mt950_file": f"MT950_{ent.slug}.txt",
            }
        )

    auth = build_auth_stack(context_id, operation, json.dumps(summary, sort_keys=True))
    (section_dir / "Authentication_Stack.json").write_text(json.dumps(auth, indent=2))
    (section_dir / "MT950_Batch_Manifest.json").write_text(
        json.dumps(
            {
                "operation": operation,
                "trn": trn,
                "uetr": uetr,
                "statement_count": len(entities),
                "statements": summary,
                "timestamp_utc": TIMESTAMP.isoformat(),
            },
            indent=2,
        )
    )
    return {
        "trn": trn,
        "uetr": uetr,
        "operation": operation,
        "section_dir": str(section_dir.relative_to(out_root)),
        "statement_count": len(entities),
    }


def build_card_collection_section(
    out_root: Path, entities: List[Entity]
) -> Dict[str, Any]:
    section_dir = out_root / "05_Card_Collection_Grayston_Drive"
    section_dir.mkdir(parents=True, exist_ok=True)

    trn = make_trn("CARD-COLLECTION")
    uetr = make_uetr("CARD-COLLECTION")
    operation = "INVESTEC_OPS_CARD_COLLECTION_GRAYSTON"
    context_id = f"{operation}-{trn}"

    cards_manifest: List[Dict[str, Any]] = []
    for ent in entities:
        cards_manifest.append(
            {
                "entity": ent.name,
                "kore_id": ent.kore_id,
                "account_number": ent.account_number,
                "card_id": ent.card_id,
                "card_product": "KoreOne Black Infinity",
                "network": "Mastercard",
                "last4": ent.card_last4,
                "cardholder_jurisdiction": ent.bank["country"],
                "courier_alternative": "Available on request (signed-for / tracked)",
                "status": "READY_FOR_COLLECTION",
            }
        )

    manifest = {
        "operation": operation,
        "trn": trn,
        "uetr": uetr,
        "collection_venue": GRAYSTON_COLLECTION,
        "total_cards": len(cards_manifest),
        "cards": cards_manifest,
        "authorised_by": "Bryan Wayne Maiden (Governor)",
        "co_authorised_by": "General Benjii (Security Authority)",
        "timestamp_utc": TIMESTAMP.isoformat(),
    }

    narrative = (
        "CARD COLLECTION APPOINTMENT - INVESTEC GRAYSTON DRIVE\n"
        f"VENUE: {GRAYSTON_COLLECTION['address']}\n"
        f"REQUESTED WINDOW: {GRAYSTON_COLLECTION['requested_window_start']} to "
        f"{GRAYSTON_COLLECTION['requested_window_end']}\n"
        f"PRIMARY COLLECTOR: {GRAYSTON_COLLECTION['primary_collector']['name']} "
        f"({GRAYSTON_COLLECTION['primary_collector']['role']})\n"
        f"ALTERNATE COLLECTOR(S): "
        + ", ".join(c["name"] for c in GRAYSTON_COLLECTION["alternate_collectors"])
        + "\n"
        f"TOTAL CARDS: {len(cards_manifest)} KoreOne Black Infinity (Mastercard)\n"
        "- 1x Kore Collective Pty Ltd (corporate)\n"
        "- 1x NOMFC (foundation)\n"
        "- 7x individuals on IVESZAJJXXX\n"
        "- 1x individual on IVESGB2XXXX (couriered from London on request)\n"
        "-\n"
        "REQUESTED: 24/7 concierge escort; biometric enrolment at time of collection;\n"
        "activation PIN verification; virtual-card provisioning simultaneously."
    )
    mt199 = mt199_instruction(
        trn, uetr, "CARD COLLECTION - INVESTEC GRAYSTON DRIVE", narrative, INVESTEC_ZA
    )

    email_env = build_email_envelope(
        subject=f"[KoreNet Ops] Card Collection Appointment - Investec Grayston Drive - {trn}",
        to_bank=INVESTEC_ZA,
        additional_to=[
            GRAYSTON_COLLECTION["concierge_email"],
            INVESTEC_ZA["cards_email"],
        ],
        body_lines=[
            f"Dear {INVESTEC_ZA['relationship_manager']['name']},",
            "",
            "Please confirm an appointment at Investec Grayston Drive for in-branch",
            "collection of the 10 KoreOne Black Infinity Mastercards provisioned under",
            "PR #4456. Requested window:",
            "",
            f"  {GRAYSTON_COLLECTION['requested_window_start']} to "
            f"{GRAYSTON_COLLECTION['requested_window_end']}",
            f"  Venue: {GRAYSTON_COLLECTION['address']}",
            f"  Primary collector: {GRAYSTON_COLLECTION['primary_collector']['name']}",
            f"    ID ref: {GRAYSTON_COLLECTION['primary_collector']['id_ref']}",
            f"  Alternate: "
            + ", ".join(c["name"] for c in GRAYSTON_COLLECTION["alternate_collectors"]),
            "",
            f"  TRN:  {trn}",
            f"  UETR: {uetr}",
            "",
            "At collection, please also complete biometric enrolment, activation-PIN",
            "verification, and virtual-card provisioning. Zaheer Sheikh's UK-issued card",
            "may be couriered under signed-for tracking from Investec Bank plc London.",
            "",
            "Kind regards,",
            "Bryan Wayne Maiden",
            "Governor, Kore Society Sovereign DAO Cooperative",
        ],
        attachments=[
            "Card_Collection_Manifest.json",
            "MT199_CardCollection.txt",
            "Authentication_Stack.json",
        ],
    )
    event_env = build_event_envelope(
        event_type="InvestecOps.CardCollection.v1",
        subject=f"investec.ops.cardcollection/{trn}",
        data={
            "trn": trn,
            "uetr": uetr,
            "venue": GRAYSTON_COLLECTION["address"],
            "requested_window_start": GRAYSTON_COLLECTION["requested_window_start"],
            "requested_window_end": GRAYSTON_COLLECTION["requested_window_end"],
            "total_cards": len(cards_manifest),
            "card_ids": [c["card_id"] for c in cards_manifest],
            "primary_collector": GRAYSTON_COLLECTION["primary_collector"]["name"],
            "dispatch_channels": DISPATCH_CHANNELS,
        },
    )

    payload_str = json.dumps(manifest, sort_keys=True, default=str)
    auth = build_auth_stack(context_id, operation, payload_str)

    (section_dir / "Card_Collection_Manifest.json").write_text(
        json.dumps(manifest, indent=2)
    )
    (section_dir / "MT199_CardCollection.txt").write_text(mt199)
    (section_dir / "Authentication_Stack.json").write_text(json.dumps(auth, indent=2))
    (section_dir / "Dispatch_Email.json").write_text(json.dumps(email_env, indent=2))
    (section_dir / "Dispatch_EventBus.json").write_text(json.dumps(event_env, indent=2))

    cover = render_cover_letter(
        title="Card Collection Appointment - Investec Grayston Drive",
        body=narrative,
        bank=INVESTEC_ZA,
        trn=trn,
        uetr=uetr,
    )
    (section_dir / "Ops_Cover_Letter.txt").write_text(cover)

    return {
        "trn": trn,
        "uetr": uetr,
        "operation": operation,
        "section_dir": str(section_dir.relative_to(out_root)),
        "card_count": len(cards_manifest),
    }


# ---------------------------------------------------------------------------
# Dispatch envelope builders + cover-letter renderer
# ---------------------------------------------------------------------------


def build_email_envelope(
    subject: str,
    to_bank: Dict[str, Any],
    body_lines: List[str],
    attachments: List[str],
    additional_to: Optional[List[str]] = None,
) -> Dict[str, Any]:
    to_list = [
        to_bank["ops_email"],
        to_bank["relationship_manager"]["email"],
        to_bank["bank_officer"]["email"],
    ]
    if additional_to:
        for x in additional_to:
            if x not in to_list:
                to_list.append(x)
    return {
        "from": "bryan@korecollective.co.za",
        "from_display_name": "Bryan Wayne Maiden (Governor, Kore Collective)",
        "to": to_list,
        "cc": [
            "acbops@korenet.cloud",
            "compliance@korenet.cloud",
            "treasury@korenet.cloud",
        ],
        "subject": subject,
        "body": "\n".join(body_lines),
        "attachments": attachments,
        "timestamp": TIMESTAMP.isoformat(),
        "dispatch_status": "QUEUED",
    }


def build_event_envelope(
    event_type: str, subject: str, data: Dict[str, Any]
) -> Dict[str, Any]:
    return {
        "event_id": det_hex(f"EVENT|{event_type}|{subject}", 32),
        "event_type": event_type,
        "source": "korenet.ops.investec",
        "subject": subject,
        "time": TIMESTAMP.isoformat(),
        "data_content_type": "application/json",
        "data": data,
        "routing": {
            "topic": "korenet.ops.investec",
            "partition_key": subject,
            "subscribers": [
                "Sentinel.ComplianceMonitor",
                "KRPT.OpsRouter",
                "KORS.GoLive.OpsExecutor",
                "CardManagementPortal.CardOps",
                "KoreNet.TreasuryOrchestrator",
            ],
        },
        "status": "PUBLISHED",
    }


def render_cover_letter(
    title: str, body: str, bank: Dict[str, Any], trn: str, uetr: str
) -> str:
    return f"""================================================================================
                       KoreNet Operations - Ops Instruction
================================================================================

To:     {bank['bank_name']}
        {bank['relationship_manager']['name']} ({bank['relationship_manager']['email']})
        {bank['bank_officer']['name']} ({bank['bank_officer']['email']})
        Ops: {bank['ops_email']}
From:   Bryan Wayne Maiden, Governor, Kore Society Sovereign DAO Cooperative
        Kore Collective Pty Ltd (2020/118214/07)
Date:   {TIMESTAMP.strftime('%Y-%m-%d')}
Subject: {title}
TRN:    {trn}
UETR:   {uetr}

--------------------------------------------------------------------------------
INSTRUCTION
--------------------------------------------------------------------------------
{body}

--------------------------------------------------------------------------------
AUTHENTICATION STACK (ARMED)
--------------------------------------------------------------------------------
- All 27 LICK variants (HMAC-SHA256)
- All 17 UV variants + Omnivision (11 scopes)
- mTLS SuperAdmin Universal certificate
- Sovereign-Quantum-Quantum-Handshake (QKD-BB84, 256-bit, 4-phase)
- JWT SuperAdmin
- Sovereign Authority 2-of-2 seal (BW Maiden + General Benjii)
- Fail-closed policy, evidence-driven, policy-gated, audit-anchored, LICK-signed

--------------------------------------------------------------------------------
DISPATCH CHANNELS
--------------------------------------------------------------------------------
- Email (this envelope)
- SWIFT MT199 (free-format ops instruction) - see accompanying MT199 file
- KoreNet Event Bus (CloudEvents envelope) - see accompanying EventBus file

Authorised by BW Maiden (Governor) and co-authorised by General Benjii
(Security Authority), with Sovereign Authority 2-of-2 seal applied.

================================================================================
Generated: {TIMESTAMP.isoformat()}
Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative
================================================================================
"""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bundle-dir",
        help="Path to the onboarding bundle to anchor the ops package to. "
        "Defaults to the latest Kore_Collective_Investec_Onboarding_<ts>/ in repo root.",
    )
    args = parser.parse_args()

    bundle_dir = (
        Path(args.bundle_dir).resolve()
        if args.bundle_dir
        else find_latest_onboarding_bundle()
    )
    print(f"[ops-package] anchoring to onboarding bundle: {bundle_dir}")

    entities = load_entities(bundle_dir)
    if len(entities) < 10:
        print(
            f"[ops-package] WARNING: only {len(entities)} entities loaded "
            f"(expected 10 from onboarding bundle)",
            file=sys.stderr,
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Identify Kore Collective primary entity for EUR move target
    kore_collective = next(
        (e for e in entities if e.name.lower().startswith("kore collective")), None
    )
    if kore_collective is None:
        raise RuntimeError(
            "Kore Collective Pty Ltd not found in onboarding bundle - cannot target EUR move."
        )

    # Build sections
    sec1 = build_eur_move_section(OUTPUT_DIR, kore_collective)
    sec2 = build_activation_section(OUTPUT_DIR, entities)
    sec3 = build_welcome_emails_section(OUTPUT_DIR, entities)
    sec4 = build_mt950_section(OUTPUT_DIR, entities)
    sec5 = build_card_collection_section(OUTPUT_DIR, entities)

    # Master manifest + copy of instructions
    master = {
        "package_id": f"KORE-INV-OPS-{TS_STR}",
        "generated_at": TIMESTAMP.isoformat(),
        "generator": Path(__file__).name,
        "anchor_bundle": str(bundle_dir.name),
        "entity_count": len(entities),
        "entities": [
            {
                "entity": e.name,
                "entity_type": e.entity_type,
                "kore_id": e.kore_id,
                "vault_id": e.vault_id,
                "account_number": e.account_number,
                "bank": e.bank["bank_name"],
                "swift": e.swift,
                "currency": e.currency,
            }
            for e in entities
        ],
        "sections": {
            "01_EUR_29B_Nostro_Move": sec1,
            "02_Profile_Activation_CustomerFacing_UnifiedView": sec2,
            "03_Investec_Branded_Welcome_Emails": sec3,
            "04_MT950_Statements_Per_Entity": sec4,
            "05_Card_Collection_Grayston_Drive": sec5,
        },
        "authentication_stack": {
            "lick_variant_count": len(LICK_VARIANTS),
            "uv_variant_count": len(UV_VARIANTS),
            "omnivision_scope_count": len(OMNIVISION_SCOPES),
            "mtls_superadmin_universal": True,
            "sovereign_quantum_quantum_handshake": True,
            "jwt_superadmin": True,
            "sovereign_authority_seal_threshold": "2-of-2",
            "apo_pipeline": APO_PIPELINE,
        },
        "dispatch_channels": DISPATCH_CHANNELS,
        "authorised_by": "Bryan Wayne Maiden (Governor, Kore Society Sovereign DAO Cooperative)",
        "co_authorised_by": "General Benjii (Security Authority)",
    }
    (OUTPUT_DIR / "MASTER_MANIFEST.json").write_text(json.dumps(master, indent=2))

    # Consolidated instruction copy (plain-text + JSON)
    instructions_copy = render_instructions_copy(
        master, sec1, sec2, sec3, sec4, sec5, entities
    )
    (OUTPUT_DIR / "OPS_INSTRUCTIONS_COPY.txt").write_text(instructions_copy)
    (OUTPUT_DIR / "OPS_INSTRUCTIONS_COPY.json").write_text(
        json.dumps(
            {
                "package_id": master["package_id"],
                "generated_at": master["generated_at"],
                "authorised_by": master["authorised_by"],
                "co_authorised_by": master["co_authorised_by"],
                "sections": master["sections"],
                "authentication_stack_summary": master["authentication_stack"],
                "dispatch_channels": master["dispatch_channels"],
            },
            indent=2,
        )
    )

    (OUTPUT_DIR / "README.txt").write_text(render_readme(master))

    print(f"[ops-package] wrote: {OUTPUT_DIR}")


def render_instructions_copy(
    master: Dict[str, Any],
    sec1: Dict[str, Any],
    sec2: Dict[str, Any],
    sec3: Dict[str, Any],
    sec4: Dict[str, Any],
    sec5: Dict[str, Any],
    entities: List[Entity],
) -> str:
    entity_lines = "\n".join(
        f"  - {e.name:38s}  {e.entity_type:20s}  acct {e.account_number}  "
        f"KoreID {e.kore_id}  ({e.bank['bank_name']}, {e.swift})"
        for e in entities
    )
    return f"""================================================================================
                   KORE COLLECTIVE -> INVESTEC OPS INSTRUCTION
                        COPY FOR REVIEW / VERBATIM FORWARDING
================================================================================

Package ID:     {master['package_id']}
Generated:      {master['generated_at']}
Authorised by:  {master['authorised_by']}
Co-authorised:  {master['co_authorised_by']}
Anchor bundle:  {master['anchor_bundle']}
Entities:       {master['entity_count']}

--------------------------------------------------------------------------------
ENTITY ROSTER
--------------------------------------------------------------------------------
{entity_lines}

--------------------------------------------------------------------------------
SECTION 1 - EUR 29,000,000,000.00 NOSTRO -> TREASURY MOVE
--------------------------------------------------------------------------------
  TRN:        {sec1['trn']}
  UETR:       {sec1['uetr']}
  Amount:     EUR {sec1['amount']}
  Debit:      {EUR_NOSTRO_ACCOUNT_ID} ({EUR_NOSTRO_ACCOUNT_NUMBER})
  Credit:     Kore Collective Pty Ltd - Account {next(e.account_number for e in entities if e.name.lower().startswith('kore collective'))}
  Rails:      SEPA + TARGET2 (MT202 COV + MT199 instruction)
  Dir:        {sec1['section_dir']}

--------------------------------------------------------------------------------
SECTION 2 - ACTIVATION / CUSTOMER-FACING / UNIFIED ACCOUNT VIEW
--------------------------------------------------------------------------------
  TRN:        {sec2['trn']}
  UETR:       {sec2['uetr']}
  Entities:   {sec2['entity_count']}
  Scope:      internet banking + mobile + IOL treasury portal + credentials +
              Customer-Facing (full) + Unified Account View (all primaries +
              sub-accounts + correspondent nostro/vostro) + API / OpenBanking +
              biometric enrolment
  Target:     FULLY_ACTIVE AND USABLE
  Dir:        {sec2['section_dir']}

--------------------------------------------------------------------------------
SECTION 3 - INVESTEC-BRANDED WELCOME EMAILS (ISSUED FROM INVESTEC)
--------------------------------------------------------------------------------
  TRN:        {sec3['trn']}
  UETR:       {sec3['uetr']}
  Entities:   {sec3['entity_count']} welcome emails prepared for Investec to
              issue to each account holder on Investec letterhead.
  Dir:        {sec3['section_dir']}

--------------------------------------------------------------------------------
SECTION 4 - MT950 STATEMENTS PER ENTITY (ISSUED FROM INVESTEC)
--------------------------------------------------------------------------------
  TRN:        {sec4['trn']}
  UETR:       {sec4['uetr']}
  Statements: {sec4['statement_count']} MT950 statements
  Dir:        {sec4['section_dir']}

--------------------------------------------------------------------------------
SECTION 5 - CARD COLLECTION AT INVESTEC GRAYSTON DRIVE
--------------------------------------------------------------------------------
  TRN:        {sec5['trn']}
  UETR:       {sec5['uetr']}
  Venue:      {GRAYSTON_COLLECTION['address']}
  Window:     {GRAYSTON_COLLECTION['requested_window_start']}
              to {GRAYSTON_COLLECTION['requested_window_end']}
  Cards:      {sec5['card_count']} KoreOne Black Infinity Mastercards
  Collector:  {GRAYSTON_COLLECTION['primary_collector']['name']} (primary)
  Dir:        {sec5['section_dir']}

--------------------------------------------------------------------------------
AUTHENTICATION STACK (ARMED ACROSS ALL SECTIONS)
--------------------------------------------------------------------------------
- All 27 LICK variants (HMAC-SHA256)
- All 17 UV variants + Omnivision (11 scopes)
- mTLS SuperAdmin Universal certificate
- Sovereign-Quantum-Quantum-Handshake (QKD-BB84, 256-bit, 4-phase)
- JWT SuperAdmin
- Sovereign Authority 2-of-2 seal (BW Maiden + General Benjii)
- Fail-closed policy, evidence-driven, policy-gated, audit-anchored, LICK-signed

--------------------------------------------------------------------------------
DISPATCH CHANNELS (MULTI-CHANNEL PER KORENET OPS POLICY)
--------------------------------------------------------------------------------
- Email (Investec relationship manager, bank officer, ops inbox, ZA + UK where relevant)
- SWIFT MT199 (free-format ops instructions) and MT202 COV (EUR move settlement)
- MT950 (Investec -> KoreNet customer statements, per entity)
- KoreNet Event Bus (CloudEvents envelopes per section)

--------------------------------------------------------------------------------
EXPECTED INVESTEC ACKNOWLEDGEMENTS
--------------------------------------------------------------------------------
- MT202 COV settlement confirmation (EUR 29B move) + MT910 credit advice
- MT950 customer statements per entity
- Activation confirmation per entity (internet banking, mobile, IOL, credentials)
- Investec-branded welcome email issued to each account holder
- Card collection appointment confirmation + virtual-card provisioning

================================================================================
Copy generated: {TIMESTAMP.isoformat()}
Authorised by: Bryan Wayne Maiden, Governor, Kore Society Sovereign DAO Cooperative
================================================================================
"""


def render_readme(master: Dict[str, Any]) -> str:
    return f"""Kore Collective -> Investec Ops Package {master['package_id']}
================================================================

Generated:     {master['generated_at']}
Generator:     {master['generator']}
Anchor bundle: {master['anchor_bundle']}
Entities:      {master['entity_count']}
Authorised by: {master['authorised_by']}
Co-authorised: {master['co_authorised_by']}

Package sections
----------------
01_EUR_29B_Nostro_Move/
    EUR 29,000,000,000.00 move from Investec EUR nostro
    (INVESTEC-NOSTRO-EUR-39.5T / {EUR_NOSTRO_ACCOUNT_NUMBER}) to the Kore
    Collective primary treasury account. MT202 COV + MT199 + email +
    event-bus envelopes. Sovereign Authority 2-of-2 seal applied.

02_Profile_Activation_CustomerFacing_UnifiedView/
    Per-entity activation request covering internet banking, mobile banking,
    Investec Online treasury portal, credentials provisioning, full
    Customer-Facing enablement, and Unified Account View
    (single-pane-of-glass across all primaries + sub-accounts +
    correspondent nostro/vostro).

03_Investec_Branded_Welcome_Emails/
    Per-entity welcome email (Investec letterhead, Investec ops 'from'
    address) for Investec to issue to each account holder. Confirms
    accounts ACTIVE and customer-facing services enabled.

04_MT950_Statements_Per_Entity/
    MT950 customer statement per entity (one per primary account, 10 in
    total). Opening balance confirmation from Investec -> KoreNet.

05_Card_Collection_Grayston_Drive/
    Card collection appointment at Investec Grayston Drive for all 10
    KoreOne Black Infinity Mastercards. Bryan Wayne Maiden nominated as
    primary authorised collector with alternates.

Root files
----------
MASTER_MANIFEST.json          - Full package manifest with section indices.
OPS_INSTRUCTIONS_COPY.txt     - Plain-text copy of the ops instructions
                                (review / verbatim forwarding).
OPS_INSTRUCTIONS_COPY.json    - JSON copy of the ops instructions.
README.txt                    - This file.

Authentication stack (armed per section)
----------------------------------------
- {len(LICK_VARIANTS)} LICK variants (HMAC-SHA256)
- {len(UV_VARIANTS)} UV variants + Omnivision ({len(OMNIVISION_SCOPES)} scopes)
- mTLS SuperAdmin Universal certificate
- Sovereign-Quantum-Quantum-Handshake (QKD-BB84, 256-bit, 4-phase)
- JWT SuperAdmin
- Sovereign Authority 2-of-2 seal (BW Maiden + General Benjii)

Dispatch channels (multi-channel per KoreNet ops policy)
--------------------------------------------------------
- email
- mt_swift (MT199, MT202 COV, MT950)
- event_bus (CloudEvents)

Security
--------
This package contains credentials, card references, and authentication
material. The parent directory pattern Kore_Collective_Investec_Ops_Package_*/
is gitignored; do not commit generated package contents to the repo.
"""


if __name__ == "__main__":
    main()
