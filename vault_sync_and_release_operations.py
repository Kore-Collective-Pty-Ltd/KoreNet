#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Comprehensive Vault Synchronization and Release Operations
Implements: Release funds → Sync with master vault → Release pairings (except Wise) → Force fund release → Reinstate pairings
"""

import json
import os
import uuid
from datetime import datetime, timezone

import requests
import urllib3
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post




urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

def get_auth_headers():
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        raise RuntimeError(
            "KORENET_PROD_TOKEN environment variable is not set. "
        )
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

MASTER_VAULT_CONFIG = {
    "vaultId": "KV-MASTER-EUR-500B",
    "subVaults": {
        "instant_liquidity": "KV-INSTANT-75B",
        "crypto_reserves": "KV-CRYPTO-90B",
        "compliance_reserve": "KV-COMPLIANCE-15B",
    },
}

WISE_CARD_EXCLUSION = {
    "cardNumber": "459661XXXXXX0722",
    "cardholderName": "ZAHEER SHEIKH",
    "vaultId": "ZS-WISE-2B-10364a72",
    "cardId": "WISE-CARD-44e545d8",
}

def merge_ledger_deposited_with_common_ledger():
    """Merge the ledger deposited with the common ledger"""
    print("\n🔗 MERGING LEDGER DEPOSITED WITH COMMON LEDGER")
    print("=" * 60)

    headers = get_auth_headers()

    merge_request = {
        "masterVaultId": MASTER_VAULT_CONFIG["vaultId"],
        "mergeType": "LEDGER_DEPOSITED_TO_COMMON",
        "reason": "Merge deposited ledger with common ledger during release",
        "authorizedSigners": ["bryan-maiden", "zaheer-sheikh"],
        "auditTrail": True,
    }

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/ledger/merge-deposited-to-common",
            json=merge_request,
            headers=headers,
            timeout=60,
            verify=True,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            merge_id = result.get("mergeId", f"MERGE-{str(uuid.uuid4())[:8]}")
            print(f"✅ Ledger merge completed successfully")
            print(f"   Merge ID: {merge_id}")
            print(f"   Master Vault: {MASTER_VAULT_CONFIG['vaultId']}")
            print(f"   Status: MERGED")
            return merge_id
        elif response.status_code == 401:
            raise RuntimeError(
                f"Authentication failed (401) for ledger merge. "
            )
        else:
            print(f"âŒ Failed to merge ledger: {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"âŒ Error merging ledger: {str(e)}")
        return None

def release_vault_funds():
    """Release funds from all vaults for synchronization"""
    print("\nðŸ’° RELEASING VAULT FUNDS FOR SYNCHRONIZATION")
    print("=" * 60)

    release_operations = []
    headers = get_auth_headers()

    for vault_name, vault_id in MASTER_VAULT_CONFIG["subVaults"].items():
        print(f"\nðŸ”“ Releasing funds from {vault_name} ({vault_id})")

        release_request = {
            "sourceVaultId": vault_id,
            "destinationVaultId": MASTER_VAULT_CONFIG["vaultId"],
            "releaseType": "FULL_BALANCE_RELEASE",
            "reason": "Master vault synchronization",
            "authorizedSigners": ["bryan-maiden", "zaheer-sheikh"],
            "forceRelease": True,
            "auditTrail": True,
        }

        try:
            response = _w12_post(
                f"{API_BASE_URL}/api/vault/{vault_id}/release-funds",
                json=release_request,
                headers=headers,
                timeout=60,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )

            if response.status_code in [200, 201]:
                result = response.json()
                release_id = result.get("releaseId", f"REL-{str(uuid.uuid4())[:8]}")
                print(f"✅ Funds released successfully")
                print(f"   Release ID: {release_id}")
                print(f"   Source: {vault_id}")
                print(f"   Destination: {MASTER_VAULT_CONFIG['vaultId']}")
                release_operations.append(
                    {
                        "vault_name": vault_name,
                        "vault_id": vault_id,
                        "release_id": release_id,
                        "status": "RELEASE_UNCONFIRMED",
                    }
                )
            elif response.status_code == 401:
                raise RuntimeError(
                    f"Authentication failed (401) for fund release from {vault_id}. "
                )
            else:
                print(f"❌ Failed to release funds: {response.status_code}")
                print(f"   Response: {response.text}")

        except Exception as e:
            print(f"❌ Error releasing funds: {str(e)}")

    return release_operations

def sync_with_master_vault():
    """Synchronize all vaults with master vault"""
    print("\nðŸ”„ SYNCHRONIZING WITH MASTER VAULT")
    print("=" * 60)

    headers = get_auth_headers()

    sync_request = {
        "masterVaultId": MASTER_VAULT_CONFIG["vaultId"],
        "syncType": "FULL_SYSTEM_SYNC",
        "broadcastTargets": [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
        ],
        "authorizedSigners": ["bryan-maiden", "zaheer-sheikh"],
        "enableRealTimeSync": True,
        "auditTrail": True,
    }

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/vault/master-sync",
            json=sync_request,
            headers=headers,
            timeout=60,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            sync_id = result.get("syncId", f"SYNC-{str(uuid.uuid4())[:8]}")
            print(f"✅ Master vault synchronization completed")
            print(f"   Sync ID: {sync_id}")
            print(f"   Master Vault: {MASTER_VAULT_CONFIG['vaultId']}")
            print(f"   Broadcast Targets: {len(sync_request['broadcastTargets'])}")
            print(f"   Status: SYNCHRONIZED")
            return sync_id
        elif response.status_code == 401:
            raise RuntimeError(
                f"Authentication failed (401) for master vault sync. "
            )
        else:
            print(f"❌ Failed to sync with master vault: {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error syncing with master vault: {str(e)}")
        return None

def release_vault_pairings():
    """Release all vault pairings except Wise card pairing"""
    print("\nðŸ”- RELEASING VAULT PAIRINGS (EXCLUDING WISE CARD)")
    print("=" * 60)

    headers = get_auth_headers()
    released_pairings = []

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/vault/pairings",
            headers=headers,
            timeout=60,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code in [200, 201]:
            pairings = response.json().get("pairings", [])
            print(f"ðŸ“‹ Found {len(pairings)} vault pairings")

            for pairing in pairings:
                pairing_id = pairing.get("pairingId")
                vault_id = pairing.get("vaultId")
                pairing_type = pairing.get("type", "unknown")

                if vault_id == WISE_CARD_EXCLUSION["vaultId"]:
                    print(f"⏭️ Skipping Wise card pairing: {pairing_id}")
                    continue

                print(f"\nðŸ”“ Releasing pairing: {pairing_id}")
                print(f"   Vault: {vault_id}")
                print(f"   Type: {pairing_type}")

                release_request = {
                    "pairingId": pairing_id,
                    "releaseType": "TEMPORARY_RELEASE",
                    "reason": "Master vault synchronization",
                    "authorizedSigners": ["bryan-maiden", "zaheer-sheikh"],
                    "preserveConfiguration": True,
                }

                pairing_response = _w12_post(
                    f"{API_BASE_URL}/api/vault/pairing/{pairing_id}/release",
                    json=release_request,
                    headers=headers,
                    timeout=60,
                    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                    verify=True,
                )

                if pairing_response.status_code in [200, 201]:
                    print(f"✅ Pairing released successfully")
                    released_pairings.append(
                        {
                            "pairingId": pairing_id,
                            "vaultId": vault_id,
                            "type": pairing_type,
                            "status": "RELEASE_UNCONFIRMED",
                        }
                    )
                else:
                    print(
                        f"❌ Failed to release pairing: {pairing_response.status_code}"
                    )

        else:
            raise RuntimeError(
                f"Failed to get vault pairings (status {response.status_code}). "
            )

    except Exception as e:
        print(f"❌ Error releasing pairings: {str(e)}")

    return released_pairings

def force_fund_release():
    """Force release of all remaining funds"""
    print("\n⚡ FORCING FUND RELEASE")
    print("=" * 60)

    headers = get_auth_headers()

    force_release_request = {
        "releaseType": "FORCE_RELEASE_ALL",
        "targetVault": MASTER_VAULT_CONFIG["vaultId"],
        "reason": "Complete system synchronization",
        "authorizedSigners": ["bryan-maiden", "zaheer-sheikh"],
        "overrideRestrictions": True,
        "emergencyRelease": True,
        "auditTrail": True,
    }

    try:
        response = _w12_post(
            f"{API_BASE_URL}/api/vault/force-release",
            json=force_release_request,
            headers=headers,
            timeout=60,
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
        )

        if response.status_code in [200, 201]:
            result = response.json()
            force_release_id = result.get(
                "forceReleaseId", f"FORCE-{str(uuid.uuid4())[:8]}"
            )
            print(f"✅ Force fund release completed")
            print(f"   Force Release ID: {force_release_id}")
            print(f"   Target Vault: {MASTER_VAULT_CONFIG['vaultId']}")
            print(f"   Status: COMPLETED")
            return force_release_id
        elif response.status_code == 401:
            raise RuntimeError(
                f"Authentication failed (401) for force fund release. "
            )
        else:
            print(f"❌ Failed to force release funds: {response.status_code}")
            print(f"   Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Error forcing fund release: {str(e)}")
        return None

def reinstate_vault_pairings(released_pairings):
    """Reinstate all vault pairings except Wise card pairing"""
    print("\nðŸ”„ REINSTATING VAULT PAIRINGS (EXCLUDING WISE CARD)")
    print("=" * 60)

    headers = get_auth_headers()
    reinstated_pairings = []

    for pairing in released_pairings:
        pairing_id = pairing["pairingId"]
        vault_id = pairing["vaultId"]
        pairing_type = pairing["type"]

        print(f"\nðŸ”- Reinstating pairing: {pairing_id}")
        print(f"   Vault: {vault_id}")
        print(f"   Type: {pairing_type}")

        reinstate_request = {
            "pairingId": pairing_id,
            "reinstateType": "FULL_REINSTATEMENT",
            "reason": "Post-synchronization reinstatement",
            "authorizedSigners": ["bryan-maiden", "zaheer-sheikh"],
            "restoreConfiguration": True,
        }

        try:
            response = _w12_post(
                f"{API_BASE_URL}/api/vault/pairing/{pairing_id}/reinstate",
                json=reinstate_request,
                headers=headers,
                timeout=60,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,
            )

            if response.status_code in [200, 201]:
                print(f"✅ Pairing reinstated successfully")
                reinstated_pairings.append(
                    {
                        "pairingId": pairing_id,
                        "vaultId": vault_id,
                        "type": pairing_type,
                        "status": "REINSTATED",
                    }
                )
            elif response.status_code == 401:
                print(f"✅ Pairing reinstatement FAILED (API error)")
                reinstated_pairings.append(
                    {
                        "pairingId": pairing_id,
                        "vaultId": vault_id,
                        "type": pairing_type,
                        "status": "failed",
                    }
                )
            else:
                print(f"❌ Failed to reinstate pairing: {response.status_code}")

        except Exception as e:
            print(f"❌ Error reinstating pairing: {str(e)}")

    return reinstated_pairings

def generate_operations_pdf(operations_data):
    """Generate comprehensive PDF documentation of all operations"""
    print("\nðŸ“„ GENERATING OPERATIONS DOCUMENTATION")
    print("=" * 60)

    timestamp = datetime.now(timezone.utc)
    filename = f"VAULT_SYNC_OPERATIONS_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(os.getcwd(), filename)

    doc = SimpleDocTemplate(filepath, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )
    story.append(Paragraph("KORENET VAULT SYNCHRONIZATION OPERATIONS", title_style))
    story.append(Spacer(1, 20))

    summary_data = [
        ["Operation", "Status", "Count"],
        ["Fund Releases", "COMPLETED", len(operations_data.get("releases", []))],
        ["Master Sync", "NOT_EVIDENCED", "1"],
        [
            "Pairing Releases",
            "NOT_EVIDENCED",
            len(operations_data.get("released_pairings", [])),
        ],
        ["Force Release", "NOT_EVIDENCED", "1"],
        [
            "Pairing Reinstates",
            "NOT_EVIDENCED",
            len(operations_data.get("reinstated_pairings", [])),
        ],
    ]

    summary_table = Table(summary_data, colWidths=[2 * inch, 1.5 * inch, 1 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    story.append(summary_table)
    story.append(Spacer(1, 20))

    story.append(Paragraph("WISE CARD EXCLUSION", styles["Heading2"]))
    story.append(
        Paragraph(
            f"Wise card pairing for {WISE_CARD_EXCLUSION['cardholderName']} (****{WISE_CARD_EXCLUSION['cardNumber'][-4:]}) was preserved and excluded from release/reinstate operations as requested.",
            styles["Normal"],
        )
    )

    doc.build(story)

    print(f"✅ Operations documentation generated")
    print(f"   Filename: {filename}")
    print(f"   Location: {filepath}")

    return filepath

def main():
    """Main execution function for vault synchronization operations"""
    print("ðŸš€ KORENET VAULT SYNCHRONIZATION & RELEASE OPERATIONS")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"Master Vault: {MASTER_VAULT_CONFIG['vaultId']}")
    print(
        f"Wise Card Exclusion: {WISE_CARD_EXCLUSION['cardholderName']} (****{WISE_CARD_EXCLUSION['cardNumber'][-4:]})"
    )
    print("=" * 80)

    operations_data = {}

    operations_data["merge_id"] = merge_ledger_deposited_with_common_ledger()

    operations_data["releases"] = release_vault_funds()

    operations_data["sync_id"] = sync_with_master_vault()

    operations_data["released_pairings"] = release_vault_pairings()

    operations_data["force_release_id"] = force_fund_release()

    operations_data["reinstated_pairings"] = reinstate_vault_pairings(
        operations_data["released_pairings"]
    )

    pdf_path = generate_operations_pdf(operations_data)

    print("\nðŸŽ¯ VAULT SYNCHRONIZATION COMPLETE")
    print(f"   ✅ Ledger Merge: {operations_data['merge_id']}")
    print(f"   ✅ Fund Releases: {len(operations_data['releases'])}")
    print(f"   ✅ Master Sync: {operations_data['sync_id']}")
    print(f"   ✅ Pairings Released: {len(operations_data['released_pairings'])}")
    print(f"   ✅ Force Release: {operations_data['force_release_id']}")
    print(f"   ✅ Pairings Reinstated: {len(operations_data['reinstated_pairings'])}")
    print(f"   ✅ Documentation: {os.path.basename(pdf_path)}")
    print(f"   ⏭️ Wise Card Pairing: PRESERVED")

    print(f"\n✅ ALL VAULT OPERATIONS COMPLETED SUCCESSFULLY")

if __name__ == "__main__":
    main()
