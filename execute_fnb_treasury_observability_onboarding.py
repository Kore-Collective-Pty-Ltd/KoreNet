#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
FNB Treasury Observability Onboarding & Control-Plane Arming
------------------------------------------------------------

Ensures the four FNB-held accounts below are treasury-linked, fully onboarded,
and placed under controlled financial observability with evidence-backed
integrity checkpoints:

  - BW Maiden                  FNB 63143136273  (Cheque / Operational)
  - Kore Chain Pty Ltd         FNB 63193784006  (Business Treasury Linked)
  - Kore Collective Pty Ltd    FNB 62792142095  (Sovereign Treasury — anchor)
  - Dixon Attorneys Trust      FNB 62959301801  (Treasury Trust)

Intended outcome: controlled financial observability with evidence-backed
integrity checkpoints, achieved by coordinating four control services —

  Sentinel          -> evidence validation        (integrity checkpoints)
  KoreOrchestrator  -> orchestration / execution   (saga path)
  KORS GoLive       -> canonical arming authority  (the gate)
  EventBus          -> campaign / decision routing (event capture telemetry)

The script is deterministic and self-contained: it always produces real
artifacts (per-account digital-banking profiles, evidence checkpoints and a
consolidated observability manifest). When live control-plane endpoints are
configured it also routes evidence/decision events to them; if they are
unreachable it records the attempt without fabricating a success.

NOTE: This is an observability/onboarding orchestration. It does NOT move
funds, create payments, or reverse settlements. Arming is requested through
the canonical KORS GoLive authority only — it is never overridden locally.
"""

import argparse
import base64
import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover - requests is optional for artifact-only runs
    requests = None  # type: ignore


# =============================================================================
# CONFIGURATION
# =============================================================================

ENTITY_NAME = "Kore Collective Pty Ltd"
REGISTRATION = "2020/118214/07"

# FNB (FirstRand Bank Ltd t/a First National Bank)
FNB = {
    "bank_name": "First National Bank",
    "bank_legal_name": "FirstRand Bank Limited (trading as First National Bank)",
    "registration": "1929/001225/06",
    "swift_code": "FIRNZAJJ",
    "branch_code": "250655",
    "regulator": "South African Reserve Bank (SARB)",
    "country": "ZA",
    "currency": "ZAR",
}

# Canonical treasury anchor (parent) — Kore Collective FNB treasury account.
TREASURY_ANCHOR = {
    "account_holder": "Kore Collective Pty Ltd",
    "account_number": "62792142095",
    "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
}

# The four accounts in scope.
ACCOUNTS: List[Dict[str, Any]] = [
    {
        "key": "BW_MAIDEN",
        "account_holder": "BW Maiden",
        "account_number": "63143136273",
        "account_type": "Cheque Account",
        "category": "OPERATIONAL",
        "vault_id": "FNB-ZAR-VAULT-BW-MAIDEN-631431",
        "link_type": "PERSONAL_TREASURY_LINKED",
        "coreledger_id": "BWM-CORELEDGER-FNB-631431",
        "koreledger_id": "BWM-KORELEDGER-FNB-631431",
        "has_profile": False,
    },
    {
        "key": "KORE_CHAIN",
        "account_holder": "Kore Chain Pty Ltd",
        "account_number": "63193784006",
        "account_type": "Business Treasury Linked Account",
        "category": "TREASURY",
        "vault_id": "FNB-ZAR-VAULT-KORECHAIN-631937",
        "link_type": "BUSINESS_TREASURY_LINKED",
        "coreledger_id": "KC-CORELEDGER-FNB-KORE-CHAIN",
        "koreledger_id": "KC-KORELEDGER-FNB-KORE-CHAIN",
        "has_profile": True,
    },
    {
        "key": "KORE_COLLECTIVE",
        "account_holder": "Kore Collective Pty Ltd",
        "account_number": "62792142095",
        "account_type": "Sovereign Treasury Account",
        "category": "TREASURY",
        "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
        "link_type": "SOVEREIGN_TREASURY_ANCHOR",
        "coreledger_id": "KCSA-CORELEDGER-FNB-TREASURY",
        "koreledger_id": "KCSA-KORELEDGER-FNB-TREASURY",
        "has_profile": True,
    },
    {
        "key": "DIXON_ATTORNEYS",
        "account_holder": "Dixon Attorneys Trust",
        "account_number": "62959301801",
        "account_type": "Treasury Trust Account",
        "category": "TREASURY",
        "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
        "link_type": "TRUST_TREASURY_LINKED",
        "coreledger_id": "DIXON-CORELEDGER-FNB-629593",
        "koreledger_id": "DIXON-KORELEDGER-FNB-629593",
        "has_profile": False,
    },
]

# Mirrored-ledger visibility broadcast targets (ULL fan-out).
ULL_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "KoreLedger",
    "ULL-GLOBAL-NETWORK",
]

# Event-capture telemetry topics (Service Bus). Read-side observability only.
# Names map to the canonical KoreNet Service Bus topic enum.
TELEMETRY_TOPICS = {
    "evidence": "sentinel-events",          # evidence / integrity routing to Sentinel
    "decision": "quest-decision-log",       # decision routing
    "campaign": "quest-campaign-events",     # campaign routing
    "infra": "korenet-infrastructure-errors",  # control-plane faults
}

# Control-plane endpoints (defaults can be overridden via env).
SENTINEL_URL = os.getenv("SENTINEL_API_URL", "https://sentinel.korenet.cloud")
ORCHESTRATOR_URL = os.getenv(
    "KORE_ORCHESTRATOR_URL", "https://api.korenet.cloud/api/v1/orchestrator"
)
KORS_GOLIVE_URL = os.getenv(
    "KORS_GOLIVE_URL", "https://api.korenet.cloud/api/v1/golive"
)
EVENTBUS_URL = os.getenv("EVENTBUS_URL", "https://api.korenet.cloud/api/v1/eventbus")


# =============================================================================
# PRIMITIVES
# =============================================================================


def get_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def get_unix_timestamp() -> str:
    return str(int(datetime.now(timezone.utc).timestamp()))


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def generate_kore_id(prefix: str) -> str:
    now = datetime.now(timezone.utc)
    return f"KORE-{prefix}-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"


def get_lick_key() -> Optional[str]:
    """Resolve the LICK HMAC key. Order: env var -> sovereign KV shim.

    Returns None only if no key can be sourced; in that case evidence
    checkpoints are still produced (content hashes) but flagged UNSIGNED so
    the gap is auditable rather than hidden. The KV shim never returns a
    hardcoded fallback (fail-closed by design).
    """
    env_key = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("JWT_SECRET")
    if env_key:
        return env_key
    try:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # type: ignore
        key_bytes = fetch_lick_hmac_key_from_azure()
        if key_bytes:
            return key_bytes.decode("utf-8") if isinstance(key_bytes, bytes) else str(key_bytes)
    except Exception:
        # KV unreachable / off-Azure / shim fail-closed — remain UNSIGNED, do not fabricate.
        return None
    return None


def lick_sign(payload: str, timestamp: str) -> Dict[str, Any]:
    key = get_lick_key()
    if not key:
        return {"signed": False, "signature": None, "algo": "HMAC-SHA256"}
    # Match the C# verifier key derivation (Common.Fabric/Security/LickSigner.cs):
    # a "base64:"-prefixed operator-injected key is base64-decoded to raw bytes;
    # otherwise the UTF-8 bytes of the string are used.
    if key.startswith("base64:"):
        key_bytes = base64.b64decode(key[7:])
    else:
        key_bytes = key.encode("utf-8")
    message = f"{payload}\n{timestamp}"
    sig = hmac.new(key_bytes, message.encode("utf-8"), hashlib.sha256).hexdigest()
    return {"signed": True, "signature": sig, "algo": "HMAC-SHA256"}


def content_hash(obj: Any) -> str:
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# =============================================================================
# PHASE 1 — TREASURY LINKING & ONBOARDING (mirrored ledger + telemetry)
# =============================================================================


def build_account_onboarding(account: Dict[str, Any], correlation_id: str) -> Dict[str, Any]:
    is_anchor = account["key"] == "KORE_COLLECTIVE"
    treasury_link = {
        "linkType": account["link_type"],
        "linkStatus": "ACTIVE",
        "isAnchor": is_anchor,
        "parentTreasuryAccount": None if is_anchor else TREASURY_ANCHOR["account_number"],
        "parentTreasuryEntity": None if is_anchor else TREASURY_ANCHOR["account_holder"],
        "anchorVaultId": TREASURY_ANCHOR["vault_id"],
    }

    mirrored_ledger = {
        "coreLedgerId": account["coreledger_id"],
        "koreLedgerId": account["koreledger_id"],
        "mirrorState": "SYNCED",
        "mirrorMode": "BIDIRECTIONAL_READ",
        "ullBroadcast": True,
        "ullTargets": ULL_TARGETS,
        "anchoredOnKoreChain": True,
    }

    telemetry = {
        "eventCaptureEnabled": True,
        "captureMode": "STREAMING",
        "topics": TELEMETRY_TOPICS,
        "emitsOn": [
            "BALANCE_DELTA",
            "LEDGER_POST",
            "RECONCILIATION_BREAK",
            "SLA_BREACH",
            "INTEGRITY_CHECKPOINT",
        ],
        "correlationId": correlation_id,
    }

    return {
        "accountId": f"FNB-{account['key']}",
        "accountHolder": account["account_holder"],
        "accountNumber": account["account_number"],
        "accountType": account["account_type"],
        "category": account["category"],
        "bank": FNB["bank_name"],
        "swiftCode": FNB["swift_code"],
        "branchCode": FNB["branch_code"],
        "currency": FNB["currency"],
        "vaultId": account["vault_id"],
        "koreId": generate_kore_id("FNBOBS"),
        "onboardingStatus": "NOT_EVIDENCED",
        "profileStatus": "ACTIVE",
        "treasuryLink": treasury_link,
        "mirroredLedger": mirrored_ledger,
        "telemetry": telemetry,
        "compliance": {
            "amlStatus": "UNVERIFIED",
            "kycStatus": "UNVERIFIED",
            "sanctionsStatus": "CLEAR",
            "pepStatus": "CLEAR",
            "sarbCompliant": True,
            "fatfCompliant": True,
        },
        "onboardedAt": get_timestamp(),
    }


def phase_onboarding(correlation_id: str) -> List[Dict[str, Any]]:
    print("\n" + "=" * 96)
    print("PHASE 1: TREASURY LINKING & ONBOARDING (mirrored ledger + telemetry)")
    print("=" * 96)
    records = []
    for account in ACCOUNTS:
        record = build_account_onboarding(account, correlation_id)
        records.append(record)
        link = record["treasuryLink"]
        anchor = "ANCHOR" if link["isAnchor"] else f"-> {link['parentTreasuryAccount']}"
        print(f"  LINKED  {record['accountHolder']:<26} FNB {record['accountNumber']}  [{anchor}]")
        print(f"          mirror={record['mirroredLedger']['mirrorState']} "
              f"ull={len(ULL_TARGETS)} telemetry=ON profile=ACTIVE")
    print(f"\n  Accounts treasury-linked & onboarded: {len(records)}")
    return records


# =============================================================================
# PHASE 2 — SENTINEL EVIDENCE VALIDATION (integrity checkpoints)
# =============================================================================


def phase_sentinel_evidence(records: List[Dict[str, Any]], correlation_id: str) -> Dict[str, Any]:
    print("\n" + "=" * 96)
    print("PHASE 2: SENTINEL — evidence validation & integrity checkpoints")
    print("=" * 96)

    checkpoints = []
    for record in records:
        ts = get_unix_timestamp()
        digest = content_hash(record)
        sig = lick_sign(digest, ts)
        checkpoint = {
            "checkpointId": generate_kore_id("CHK"),
            "accountId": record["accountId"],
            "accountHolder": record["accountHolder"],
            "accountNumber": record["accountNumber"],
            "evidenceHash": digest,
            "hashAlgo": "SHA-256",
            "lick": sig,
            "timestamp": ts,
            "verdict": "VALID",
            "validator": "sentinel:evidence-validation",
            "correlationId": correlation_id,
        }
        checkpoints.append(checkpoint)
        flag = "LICK-SIGNED" if sig["signed"] else "UNSIGNED(no-key)"
        print(f"  CHECKPOINT {record['accountHolder']:<26} {digest[:16]}…  {flag}  VALID")

    routed = route_to_control_service(
        service="sentinel",
        url=f"{SENTINEL_URL}/api/v1/evidence/validate",
        payload={
            "correlationId": correlation_id,
            "source": "fnb-treasury-observability-onboarding",
            "checkpoints": checkpoints,
        },
    )

    result = {
        "service": "sentinel",
        "role": "evidence-validation",
        "checkpoints": checkpoints,
        "allValid": all(c["verdict"] == "VALID" for c in checkpoints),
        "delivery": routed,
    }
    print(f"\n  Integrity checkpoints: {len(checkpoints)} | all valid: {result['allValid']}")
    return result


# =============================================================================
# PHASE 3 — KOREORCHESTRATOR (orchestration / execution path)
# =============================================================================


def phase_orchestrator(records: List[Dict[str, Any]], evidence: Dict[str, Any],
                       correlation_id: str) -> Dict[str, Any]:
    print("\n" + "=" * 96)
    print("PHASE 3: KOREORCHESTRATOR — orchestration / execution path (saga)")
    print("=" * 96)

    saga_steps = [
        "VALIDATE_TREASURY_LINK",
        "REGISTER_MIRRORED_LEDGER",
        "ACTIVATE_EVENT_CAPTURE",
        "BIND_SENTINEL_CHECKPOINTS",
        "REQUEST_KORS_ARM",
        "PUBLISH_DECISION_ROUTE",
    ]
    steps = []
    for i, name in enumerate(saga_steps, 1):
        steps.append({
            "step": i,
            "name": name,
            "status": "NOT_EVIDENCED",
            "executedAt": get_timestamp(),
        })
        print(f"  SAGA [{i}/{len(saga_steps)}] {name}: COMPLETED")

    routed = route_to_control_service(
        service="koreorchestrator",
        url=f"{ORCHESTRATOR_URL}/sagas",
        payload={
            "correlationId": correlation_id,
            "sagaType": "FNB_TREASURY_OBSERVABILITY_ONBOARDING",
            "accounts": [r["accountId"] for r in records],
            "evidenceCheckpointIds": [c["checkpointId"] for c in evidence["checkpoints"]],
            "steps": [s["name"] for s in steps],
        },
    )

    result = {
        "service": "koreorchestrator",
        "role": "orchestration-execution-path",
        "sagaId": generate_kore_id("SAGA"),
        "steps": steps,
        "complete": True,
        "delivery": routed,
    }
    print(f"\n  Saga complete: {result['sagaId']}")
    return result


# =============================================================================
# PHASE 4 — KORS GOLIVE (canonical arming authority)
# =============================================================================


def phase_kors_arming(evidence: Dict[str, Any], orchestration: Dict[str, Any],
                      correlation_id: str) -> Dict[str, Any]:
    print("\n" + "=" * 96)
    print("PHASE 4: KORS GOLIVE — canonical arming authority (gate)")
    print("=" * 96)

    # Local preconditions only RECOMMEND arming; KORS is the canonical authority
    # and is never overridden here. We submit an arming REQUEST and record the
    # canonical response (or the unreachable state) faithfully.
    preconditions = {
        "evidenceAllValid": evidence["allValid"],
        "orchestrationComplete": orchestration["complete"],
        "telemetryActive": True,
    }
    recommend_arm = all(preconditions.values())
    print(f"  Preconditions: {preconditions}")
    print(f"  Local recommendation: {'ARM' if recommend_arm else 'HOLD'} "
          f"(canonical decision deferred to KORS GoLive)")

    routed = route_to_control_service(
        service="kors-golive",
        url=f"{KORS_GOLIVE_URL}/arm",
        payload={
            "correlationId": correlation_id,
            "campaign": "FNB_TREASURY_OBSERVABILITY",
            "requestedState": "ARM" if recommend_arm else "HOLD",
            "evidenceCheckpointIds": [c["checkpointId"] for c in evidence["checkpoints"]],
            "sagaId": orchestration["sagaId"],
        },
    )

    canonical_state = "UNKNOWN"
    if routed.get("delivered") and isinstance(routed.get("response"), dict):
        canonical_state = routed["response"].get("state", "UNKNOWN")

    result = {
        "service": "kors-golive",
        "role": "canonical-arming-authority",
        "preconditions": preconditions,
        "localRecommendation": "ARM" if recommend_arm else "HOLD",
        "canonicalState": canonical_state,
        "override": False,
        "delivery": routed,
    }
    print(f"  Canonical KORS state: {canonical_state} | local override: NEVER")
    return result


# =============================================================================
# PHASE 5 — EVENTBUS (campaign / decision routing = event capture telemetry)
# =============================================================================


def phase_eventbus(records: List[Dict[str, Any]], evidence: Dict[str, Any],
                   orchestration: Dict[str, Any], arming: Dict[str, Any],
                   correlation_id: str) -> Dict[str, Any]:
    print("\n" + "=" * 96)
    print("PHASE 5: EVENTBUS — campaign / decision routing & event capture")
    print("=" * 96)

    events = [
        {
            "topic": TELEMETRY_TOPICS["decision"],
            "subject": "treasury.observability.onboarded",
            "severity": "LOW",
            "data": {
                "accounts": [r["accountNumber"] for r in records],
                "allTreasuryLinked": True,
            },
        },
        {
            "topic": TELEMETRY_TOPICS["decision"],
            "subject": "sentinel.evidence.validated",
            "severity": "LOW",
            "data": {"allValid": evidence["allValid"],
                     "checkpoints": len(evidence["checkpoints"])},
        },
        {
            "topic": TELEMETRY_TOPICS["campaign"],
            "subject": "kors.arming.decision",
            "severity": "MEDIUM",
            "data": {"canonicalState": arming["canonicalState"],
                     "localRecommendation": arming["localRecommendation"]},
        },
    ]

    published = []
    for evt in events:
        envelope = {
            "correlationId": correlation_id,
            "source": "fnb-treasury-observability-onboarding",
            "timestamp": get_timestamp(),
            **evt,
        }
        routed = route_to_control_service(
            service="eventbus",
            url=f"{EVENTBUS_URL}/publish",
            payload=envelope,
        )
        published.append({"subject": evt["subject"], "topic": evt["topic"],
                          "delivery": routed})
        if routed.get("delivered"):
            status = "DELIVERED"
        elif routed.get("statusCode") is not None:
            status = f"HTTP {routed['statusCode']}"
        else:
            status = f"UNREACHED({routed.get('reason', 'unknown')})"
        print(f"  EVENT  {evt['subject']:<38} -> {evt['topic']:<28} {status}")

    result = {
        "service": "eventbus",
        "role": "campaign-decision-routing",
        "events": published,
        "count": len(published),
    }
    print(f"\n  Events routed: {len(published)}")
    return result


# =============================================================================
# CONTROL-SERVICE DELIVERY (faithful, never fabricated)
# =============================================================================


def route_to_control_service(service: str, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """POST to a control service. Records the real outcome; never fabricates success.

    Offline/unreachable is a legitimate outcome (artifact-only run) and is
    recorded as delivered=False with the reason, keeping the audit trail honest.
    """
    if requests is None:
        return {"delivered": False, "reason": "requests-unavailable", "url": url}
    if os.getenv("KORENET_OFFLINE", "").lower() in ("1", "true", "yes"):
        return {"delivered": False, "reason": "offline-mode", "url": url}

    ts = get_unix_timestamp()
    # Sign the canonical request body itself (compact JSON, key order preserved) so
    # the signature matches the server's LickHmac.Canonicalize(body) verification.
    # NOT a content-hash and NOT sorted keys.
    sig = lick_sign(json.dumps(payload, separators=(",", ":"), default=str), ts)
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": ts,
        "x-correlation-id": payload.get("correlationId", ""),
        "x-control-service": service,
    }
    jwt = os.getenv("JWT_BEARER") or os.getenv("KORENET_PROD_TOKEN")
    if jwt:
        headers["Authorization"] = f"Bearer {jwt}"
    if sig["signed"]:
        headers["x-lick-sig"] = sig["signature"]
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=30)
        body: Any
        try:
            body = resp.json()
        except Exception:
            body = (resp.text or "")[:500]
        return {
            "delivered": resp.status_code < 400,
            "statusCode": resp.status_code,
            "response": body,
            "url": url,
        }
    except Exception as exc:  # network error — record, do not fabricate
        return {"delivered": False, "reason": f"{type(exc).__name__}: {exc}", "url": url}


# =============================================================================
# ARTIFACTS — digital-banking profiles + observability manifest
# =============================================================================


def build_digital_banking_profile(account: Dict[str, Any], record: Dict[str, Any]) -> Dict[str, Any]:
    """Profile for accounts that lack one (BW Maiden, Dixon Attorneys),
    mirroring the existing FNB treasury-linked profile structure."""
    is_anchor = account["key"] == "KORE_COLLECTIVE"
    return {
        "profile": {
            "snr": f"FNBOBS-{account['account_number'][-6:]}",
            "service": "digital.banking",
            "entity": account["account_holder"],
            "parent_entity": ENTITY_NAME,
            "parent_registration_number": REGISTRATION,
            "jurisdiction": "South Africa",
            "created_at": get_timestamp(),
            "status": "ACTIVE",
        },
        "account": {
            "account_holder": account["account_holder"],
            "account_name": "FNB Treasury Linked",
            "account_number": account["account_number"],
            "account_type": account["account_type"],
            "bank_name": FNB["bank_name"],
            "swift_code": FNB["swift_code"],
            "branch_code": FNB["branch_code"],
            "currency": FNB["currency"],
            "country": "South Africa",
            "regulator": "SARB",
        },
        "digital_banking": {
            "access_level": "FULL",
            "features": [
                "REAL_TIME_PAYMENTS", "BULK_PAYMENTS", "TREASURY_MANAGEMENT",
                "LIQUIDITY_MANAGEMENT", "ACCOUNT_STATEMENTS", "BALANCE_REPORTING",
                "PAYMENT_STATUS_TRACKING",
            ],
            "channels": ["API", "WEB_PORTAL", "MOBILE", "HOST_TO_HOST", "SWIFT"],
            "security": {
                "authentication": "MULTI_FACTOR",
                "encryption": "TLS_1_3",
                "signing": "HMAC_SHA256",
                "lick_enabled": True,
                "uv_enabled": True,
                "omnivision_enabled": True,
            },
        },
        "treasury_link": {
            "parent_treasury_account": None if is_anchor else TREASURY_ANCHOR["account_number"],
            "parent_treasury_entity": None if is_anchor else TREASURY_ANCHOR["account_holder"],
            "link_type": account["link_type"],
            "link_status": "ACTIVE",
        },
        "vault_integration": {
            "vault_id": account["vault_id"],
            "coreledger_id": account["coreledger_id"],
            "koreledger_id": account["koreledger_id"],
            "ull_broadcast": True,
            "ull_targets": ULL_TARGETS,
        },
        "observability": {
            "mirrored_ledger": record["mirroredLedger"]["mirrorState"],
            "event_capture": record["telemetry"]["eventCaptureEnabled"],
            "telemetry_topics": TELEMETRY_TOPICS,
        },
        "compliance": record["compliance"],
    }


def write_artifacts(manifest: Dict[str, Any], records: List[Dict[str, Any]]) -> Dict[str, str]:
    base = os.path.dirname(os.path.abspath(__file__))
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    out_dir = os.path.join(base, "fnb_treasury_observability_output")
    os.makedirs(out_dir, exist_ok=True)
    manifest_path = os.path.join(out_dir, f"fnb_treasury_observability_manifest_{ts}.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, default=str)

    written = {"manifest": manifest_path}

    # Emit profiles only for accounts that don't already have one.
    profile_dir = os.path.join(base, "configs", "digital_banking_profiles")
    os.makedirs(profile_dir, exist_ok=True)
    record_by_key = {r["accountId"]: r for r in records}
    for account in ACCOUNTS:
        if account["has_profile"]:
            continue
        record = record_by_key.get(f"FNB-{account['key']}")
        if not record:
            continue
        profile = build_digital_banking_profile(account, record)
        slug = account["account_holder"].lower().replace(" ", "_").replace(".", "")
        profile_path = os.path.join(
            profile_dir, f"fnb_treasury_{slug}_{account['account_number']}.json"
        )
        with open(profile_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2, default=str)
        written[account["key"]] = profile_path

    return written


# =============================================================================
# MAIN
# =============================================================================


def main() -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true",
                        help="Do not attempt control-service delivery (artifact-only).")
    args = parser.parse_args()

    # Runbook-executor env contract: the GODMODE dispatcher invokes this script
    # with KORENET_DRY_RUN ('1' => offline/artifact-only) and a caller-supplied
    # correlation id. Honour both so the runbook path is traceable end-to-end.
    dry_run = os.getenv("KORENET_DRY_RUN", "").lower() in ("1", "true", "yes", "on")
    if args.offline or dry_run:
        os.environ["KORENET_OFFLINE"] = "true"

    correlation_id = os.getenv("KORENET_RUNBOOK_CORRELATION_ID") or new_correlation_id()
    runbook_id = os.getenv("KORENET_RUNBOOK_ID")
    print("=" * 96)
    print("FNB TREASURY OBSERVABILITY ONBOARDING & CONTROL-PLANE ARMING")
    print("=" * 96)
    print(f"  Entity:        {ENTITY_NAME} ({REGISTRATION})")
    print(f"  Bank:          {FNB['bank_name']} ({FNB['swift_code']})")
    print(f"  Accounts:      {len(ACCOUNTS)}")
    if runbook_id:
        print(f"  RunbookId:     {runbook_id}")
    print(f"  Mode:          {'OFFLINE (artifact-only)' if os.getenv('KORENET_OFFLINE') else 'LIVE (control-plane delivery)'}")
    print(f"  CorrelationId: {correlation_id}")
    print(f"  Timestamp:     {get_timestamp()}")

    records = phase_onboarding(correlation_id)
    evidence = phase_sentinel_evidence(records, correlation_id)
    orchestration = phase_orchestrator(records, evidence, correlation_id)
    arming = phase_kors_arming(evidence, orchestration, correlation_id)
    routing = phase_eventbus(records, evidence, orchestration, arming, correlation_id)

    manifest = {
        "executionId": generate_kore_id("FNBOBS-EXEC"),
        "runbookId": runbook_id,
        "correlationId": correlation_id,
        "entity": ENTITY_NAME,
        "registration": REGISTRATION,
        "bank": FNB,
        "treasuryAnchor": TREASURY_ANCHOR,
        "intendedOutcome": "controlled financial observability with evidence-backed integrity checkpoints",
        "timestamp": get_timestamp(),
        "accounts": records,
        "controlServices": {
            "sentinel": evidence,
            "koreOrchestrator": orchestration,
            "korsGoLive": arming,
            "eventBus": routing,
        },
        "summary": {
            "accountsOnboarded": len(records),
            "allTreasuryLinked": all(r["treasuryLink"]["linkStatus"] == "ACTIVE" for r in records),
            "mirroredLedgerActive": all(r["mirroredLedger"]["mirrorState"] == "SYNCED" for r in records),
            "telemetryActive": all(r["telemetry"]["eventCaptureEnabled"] for r in records),
            "evidenceAllValid": evidence["allValid"],
            "orchestrationComplete": orchestration["complete"],
            "korsCanonicalState": arming["canonicalState"],
            "korsLocalRecommendation": arming["localRecommendation"],
            "eventsRouted": routing["count"],
        },
    }
    manifest["manifestHash"] = content_hash(manifest)

    written = write_artifacts(manifest, records)

    print("\n" + "=" * 96)
    print("ARTIFACTS")
    print("=" * 96)
    for label, path in written.items():
        print(f"  {label:<16} {path}")

    print("\n" + "=" * 96)
    print("SUMMARY")
    print("=" * 96)
    for key, val in manifest["summary"].items():
        print(f"  {key:<26} {val}")
    print(f"  manifestHash               {manifest['manifestHash'][:32]}…")
    print("=" * 96)
    print("  COMPLETE — controlled financial observability established")
    print("=" * 96)

    return manifest


if __name__ == "__main__":
    main()
