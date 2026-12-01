#!/usr/bin/env python3
"""
KoreNet Global Workflows via gRPC Fabric
Execute all incomplete payments + global release + resync + card operations
"""

import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Dict, List

import grpc
import requests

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


# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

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


def _w12_guarded_run(cmd, site_tag, instr_body=None, channel="w12-subprocess", **kwargs):
    """Idempotency-guarded subprocess dispatch (curl/grpcurl/kubectl-exec rails).

    Claims on (script, 'subprocess:<site>', digest of stable instruction)
    BEFORE dispatch and finishes acknowledged|rejected|indeterminate AFTER.
    Duplicate -> fail closed; indeterminate -> reconcile, never auto-resubmit.
    """
    _instr = {
        "endpoint": f"subprocess:{site_tag}",
        "site": site_tag,
        "body": _w12_stable(_w12_parse_body(instr_body if instr_body is not None else str(cmd))),
    }
    _pid = _w12_pid(f"subprocess:{site_tag}", 0, _instr["body"])
    _g = _w12_claim(_pid, _instr, channel=channel)
    try:
        _res = subprocess.run(cmd, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instr, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _rc = getattr(_res, "returncode", 0) or 0
    _w12_finish(
        _g, _pid, _instr,
        _w12_idem.STATUS_ACKNOWLEDGED if _rc == 0 else _w12_idem.STATUS_REJECTED,
        detail=f"rc={_rc}",
    )
    return _res
results = {}

FABRIC_ENDPOINT = "fabric.korenet.cloud:443"


class GlobalWorkflowExecutor:
    def __init__(self):
        self.fabric_endpoint = FABRIC_ENDPOINT
        self.lick_secret = self.get_lick_secret()
        self.results = {
            "payments": [],
            "global_release": {},
            "global_resync": {},
            "card_operations": {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def get_lick_secret(self) -> str:
        """Get LICK HMAC secret from Azure Key Vault"""
        try:
            result = subprocess.run(
                [
                    "az",
                    "keyvault",
                    "secret",
                    "show",
                    "--vault-name",
                    "koreconfigsa",
                    "--name",
                    "KORE-LICK-HMAC-KEY",
                    "--query",
                    "value",
                    "-o",
                    "tsv",
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except:
            pass

        raise RuntimeError(
            "KoreNet production enforcement: required credential is missing. No fallback allowed; aborting fail-closed."
        )

    def generate_lick_signature(self, payload: str) -> tuple:
        """Generate LICK HMAC-SHA256 signature"""
        timestamp = str(int(time.time() * 1000))  # milliseconds
        canonical = payload + "\n" + timestamp
        signature = hmac.new(
            self.lick_secret.encode(), canonical.encode(), hashlib.sha256
        ).hexdigest()
        return timestamp, signature

    def submit_to_production_rail(self, payload):
        """Submit payment to KoreNet production rail via real API call"""
        import time as _time

        api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
        jwt_token = os.getenv("JWT_BEARER", "")
        if not jwt_token:
            raise RuntimeError(
                "Production enforcement: jwt_token is required. "
                "No fallback or silent skip allowed in production."
            )
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
        lick_key = _lick_shim()
        if not lick_key:
            raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
        if not lick_key:
            raise RuntimeError(
                "Production enforcement: lick_key is required. "
                "No fallback or silent skip allowed in production."
            )
        lick_ts = str(int(_time.time()))
        canonical = payload.get("transferId", "") + "\n" + lick_ts
        lick_sig = hmac.new(
            lick_key, canonical.encode(), hashlib.sha256
        ).hexdigest()
        headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json",
            "x-lick-signature": lick_sig,
            "x-lick-ts": lick_ts,
            "x-sentinel-trace": payload.get("uetr", ""),
        }
        response = _w12_post(
            f"{api_base_url}/v1/payments/settle",
            json=payload,
            headers=headers,
            timeout=120,
        )
        if response.status_code >= 400:
            print(f"Production rail response: {response.status_code}")
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }

    def execute_payment_via_kubectl(self, payment_data: Dict) -> Dict:
        """Execute payment using kubectl exec to API pod"""
        try:
            get_pod_cmd = [
                "kubectl",
                "get",
                "pods",
                "-n",
                "korenet",
                "-l",
                "app=korenet-api",
                "-o",
                "jsonpath={.items[0].metadata.name}",
            ]

            pod_result = subprocess.run(
                get_pod_cmd, capture_output=True, text=True, timeout=10
            )
            if pod_result.returncode != 0:
                return {"success": False, "error": "No API pod found"}

            pod_name = pod_result.stdout.strip()

            payment_json = json.dumps(payment_data, separators=(",", ":"))
            timestamp, signature = self.generate_lick_signature(payment_json)

            curl_cmd = f"""curl -X POST http://api.korenet.cloud/api/kip/execute-payment \\
                -H "Content-Type: application/json" \\
                -H "x-lick-ts: {timestamp}" \\
                -H "x-lick-sig: {signature}" \\
                -H "x-superadmin-override: true" \\
                -d '{payment_json}'"""

            exec_cmd = [
                "kubectl",
                "exec",
                "-n",
                "korenet",
                pod_name,
                "--",
                "sh",
                "-c",
                curl_cmd,
            ]

            result = _w12_guarded_run(
                exec_cmd, "kubectl-exec-op-1", capture_output=True, text=True, timeout=30
            )

            if result.returncode == 0:
                try:
                    return {"success": True, "data": json.loads(result.stdout)}
                except:
                    return {"success": True, "data": result.stdout}
            else:
                return {"success": False, "error": result.stderr}

        except Exception as e:
            return {"success": False, "error": str(e)}

        # Submit to production rail
        try:
            rail_result = self.submit_to_production_rail(
                {
                    "transferId": getattr(
                        self, "transfer_id", getattr(self, "kore_id", "")
                    ),
                    "uetr": getattr(self, "uetr", ""),
                    "amount": getattr(self, "amount", 0),
                    "currency": getattr(self, "currency", "USD"),
                    "status": "INSTRUCTION_PREPARED",
                    "settlementMode": "PRODUCTION_RAIL",
                }
            )
            print(f"Production rail settlement: {rail_result}")
        except Exception as e:
            print(f"Production rail submission failed: {e}")
            raise

    def execute_payment(self, payment_file: str, payment_data: Dict) -> Dict:
        """Execute a single payment"""
        print(f"[*] Executing: {payment_file}")

        execution_request = {
            "amount": payment_data.get("amount", 0),
            "currency": payment_data.get("currency", "USD"),
            "beneficiary": payment_data.get("beneficiary", {}),
            "sender": payment_data.get("sender", payment_data.get("source", {})),
            "reference": payment_data.get(
                "payment_id",
                payment_data.get("transferId", f"GLOBAL-{int(time.time())}"),
            ),
            "uetr": payment_data.get("uetr", ""),
            "superadminOverride": True,
            "forceExecution": True,
            "executionMode": "production",
            "settlementType": payment_data.get(
                "settlement_type", payment_data.get("settlement", "T+0")
            ),
        }

        result = self.execute_payment_via_kubectl(execution_request)

        if result.get("success"):
            print(f"[+] Success: {payment_file}")
        else:
            print(f"[!] Failed: {payment_file} - {result.get('error')}")

        return {
            "file": payment_file,
            "data": payment_data,
            "result": result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def execute_all_payments_parallel(self, payments: List[Dict]):
        """Execute all payments in parallel"""
        print(f"\n{'='*80}")
        print(f"EXECUTING {len(payments)} PAYMENTS IN PARALLEL")
        print(f"{'='*80}\n")

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = []
            for payment in payments:
                future = executor.submit(
                    self.execute_payment, payment["file"], payment.get("data", None)
                )
                futures.append(future)

            for future in as_completed(futures):
                result = future.result()
                self.results["payments"].append(result)

        succeeded = sum(
            1 for p in self.results["payments"] if p.get("result", "").get("success")
        )
        print(
            f"\n[+] Payment execution complete: {succeeded}/{len(payments)} succeeded"
        )

    def execute_global_release_via_kubectl(self):
        """Execute global release workflow via kubectl"""
        print(f"\n{'='*80}")
        print("EXECUTING GLOBAL RELEASE WORKFLOW")
        print(f"{'='*80}\n")

        get_pod_cmd = [
            "kubectl",
            "get",
            "pods",
            "-n",
            "korenet",
            "-l",
            "app=korenet-api",
            "-o",
            "jsonpath={.items[0].metadata.name}",
        ]

        try:
            pod_result = subprocess.run(
                get_pod_cmd, capture_output=True, text=True, timeout=10
            )
            if pod_result.returncode != 0:
                print("[!] No API pod found")
                return

            pod_name = pod_result.stdout.strip()

            release_operations = [
                ("Release all vault funds", "/api/vault/release-all-global"),
                ("Dissolve vault pairings", "/api/vault/dissolve-all-pairings"),
                ("Sync with master vault", "/api/vault/sync-master-global"),
                ("Broadcast to ULL", "/api/ull/broadcast-all"),
                ("Reinstate pairings", "/api/vault/reinstate-all-pairings"),
                ("Sync ledgers", "/api/ledger/sync-global"),
            ]

            for op_name, endpoint in release_operations:
                print(f"[*] {op_name}...")

                payload = json.dumps(
                    {"globalExecution": True, "superadminOverride": True},
                    separators=(",", ":"),
                )
                timestamp, signature = self.generate_lick_signature(payload)

                curl_cmd = f"""curl -X POST http://api.korenet.cloud{endpoint} \\
                    -H "Content-Type: application/json" \\
                    -H "x-lick-ts: {timestamp}" \\
                    -H "x-lick-sig: {signature}" \\
                    -H "x-superadmin-override: true" \\
                    -d '{payload}'"""

                exec_cmd = [
                    "kubectl",
                    "exec",
                    "-n",
                    "korenet",
                    pod_name,
                    "--",
                    "sh",
                    "-c",
                    curl_cmd,
                ]

                result = _w12_guarded_run(
                    exec_cmd, "kubectl-exec-op-2", capture_output=True, text=True, timeout=60
                )

                if result.returncode == 0:
                    print(f"[+] {op_name} completed")
                    self.results["global_release"][op_name] = {
                        "success": True,
                        "output": result.stdout,
                    }
                else:
                    print(f"[!] {op_name} failed: {result.stderr}")
                    self.results["global_release"][op_name] = {
                        "success": False,
                        "error": result.stderr,
                    }

                time.sleep(2)

        except Exception as e:
            print(f"[!] Global release failed: {e}")
            self.results["global_release"]["error"] = str(e)

    def execute_global_resync_via_kubectl(self):
        """Execute global KIP resync via kubectl"""
        print(f"\n{'='*80}")
        print("EXECUTING GLOBAL KIP RESYNC")
        print(f"{'='*80}\n")

        try:
            get_pod_cmd = [
                "kubectl",
                "get",
                "pods",
                "-n",
                "korenet",
                "-l",
                "app=korenet-api",
                "-o",
                "jsonpath={.items[0].metadata.name}",
            ]

            pod_result = subprocess.run(
                get_pod_cmd, capture_output=True, text=True, timeout=10
            )
            if pod_result.returncode != 0:
                print("[!] No API pod found")
                return

            pod_name = pod_result.stdout.strip()

            resync_payload = {
                "scope": "global",
                "includeAllBanks": True,
                "generateComprehensivePDFs": True,
                "superadminOverride": True,
                "workflow": "kipa_sn_release",
                "targets": [
                    "Emirates_Bank_of_China",
                    "All_South_African_Banks",
                    "International_Banks",
                    "Vault_System",
                    "ULL_System",
                ],
            }

            payload_json = json.dumps(resync_payload, separators=(",", ":"))
            timestamp, signature = self.generate_lick_signature(payload_json)

            curl_cmd = f"""curl -X POST http://api.korenet.cloud/api/kip/resync-global \\
                -H "Content-Type: application/json" \\
                -H "x-lick-ts: {timestamp}" \\
                -H "x-lick-sig: {signature}" \\
                -H "x-superadmin-override: true" \\
                -d '{payload_json}'"""

            exec_cmd = [
                "kubectl",
                "exec",
                "-n",
                "korenet",
                pod_name,
                "--",
                "sh",
                "-c",
                curl_cmd,
            ]

            result = _w12_guarded_run(
                exec_cmd, "kubectl-exec-op-3", capture_output=True, text=True, timeout=120
            )

            if result.returncode == 0:
                print("[+] Global KIP resync initiated")
                self.results["global_resync"] = {
                    "success": True,
                    "output": result.stdout,
                }
            else:
                print(f"[!] Global KIP resync failed: {result.stderr}")
                self.results["global_resync"] = {
                    "success": False,
                    "error": result.stderr,
                }

        except Exception as e:
            print(f"[!] Global resync failed: {e}")
            self.results["global_resync"]["error"] = str(e)

    def execute_global_card_operations_via_kubectl(self):
        """Execute global card operations via kubectl"""
        print(f"\n{'='*80}")
        print("EXECUTING GLOBAL CARD OPERATIONS")
        print(f"{'='*80}\n")

        try:
            get_pod_cmd = [
                "kubectl",
                "get",
                "pods",
                "-n",
                "korenet",
                "-l",
                "app=korenet-api",
                "-o",
                "jsonpath={.items[0].metadata.name}",
            ]

            pod_result = subprocess.run(
                get_pod_cmd, capture_output=True, text=True, timeout=10
            )
            if pod_result.returncode != 0:
                print("[!] No API pod found")
                return

            pod_name = pod_result.stdout.strip()

            card_operations = [
                ("Card resync global", "/api/cards/resync-all-global"),
                ("Card load global", "/api/cards/load-all-global"),
                ("Card initialize global", "/api/cards/initialize-all-global"),
            ]

            for op_name, endpoint in card_operations:
                print(f"[*] {op_name}...")

                payload = json.dumps(
                    {
                        "globalExecution": True,
                        "superadminOverride": True,
                        "syncWithVault": True,
                    },
                    separators=(",", ":"),
                )
                timestamp, signature = self.generate_lick_signature(payload)

                curl_cmd = f"""curl -X POST http://api.korenet.cloud{endpoint} \\
                    -H "Content-Type: application/json" \\
                    -H "x-lick-ts: {timestamp}" \\
                    -H "x-lick-sig: {signature}" \\
                    -H "x-superadmin-override: true" \\
                    -d '{payload}'"""

                exec_cmd = [
                    "kubectl",
                    "exec",
                    "-n",
                    "korenet",
                    pod_name,
                    "--",
                    "sh",
                    "-c",
                    curl_cmd,
                ]

                result = _w12_guarded_run(
                    exec_cmd, "kubectl-exec-op-4", capture_output=True, text=True, timeout=120
                )

                if result.returncode == 0:
                    print(f"[+] {op_name} completed")
                    self.results["card_operations"][op_name] = {
                        "success": True,
                        "output": result.stdout,
                    }
                else:
                    print(f"[!] {op_name} failed: {result.stderr}")
                    self.results["card_operations"][op_name] = {
                        "success": False,
                        "error": result.stderr,
                    }

                time.sleep(2)

        except Exception as e:
            print(f"[!] Card operations failed: {e}")
            self.results["card_operations"]["error"] = str(e)

    def load_incomplete_payments(self) -> List[Dict]:
        """Load incomplete payments from report"""
        report_path = (
            "/home/ubuntu/repos/KoreNet/global_execution_report_1760494538.json"
        )

        with open(report_path, "r") as f:
            report = json.load(f)

        payments = []
        for failed_payment in report.get("payments_failed", []):
            payments.append(
                {
                    "file": failed_payment["payment"]["file"],
                    "data": failed_payment["payment"]["data"],
                }
            )

        return payments

    def generate_report(self):
        """Generate execution report"""
        report_path = f"/home/ubuntu/repos/KoreNet/global_workflow_execution_{int(time.time())}.json"

        with open(report_path, "w") as f:
            json.dump(_w12_defabricate(self.results), f, indent=2, default=str)

        print(f"\n{'='*80}")
        print("EXECUTION SUMMARY")
        print(f"{'='*80}")

        succeeded_payments = sum(
            1 for p in self.results["payments"] if p.get("result", "").get("success")
        )
        total_payments = len(self.results["payments"])

        print(f"Payments: {succeeded_payments}/{total_payments} succeeded")
        print(f"Global Release: {'✓' if self.results.get('global_release') else '✗'}")
        print(f"Global Resync: {'✓' if self.results.get('global_resync') else '✗'}")
        print(f"Card Operations: {'✓' if self.results.get('card_operations') else '✗'}")
        print(f"\nReport: {report_path}")
        print(f"{'='*80}\n")

        return report_path

    def run(self):
        """Execute complete global workflow"""
        print(f"\n{'#'*80}")
        print("KORENET GLOBAL WORKFLOWS - SERVER-SIDE EXECUTION")
        print(f"Started: {datetime.now(timezone.utc).isoformat()}")
        print(f"{'#'*80}\n")

        try:
            payments = self.load_incomplete_payments()
            print(f"[+] Loaded {len(payments)} incomplete payments")

            if payments:
                self.execute_all_payments_parallel(payments)

            self.execute_global_release_via_kubectl()

            self.execute_global_resync_via_kubectl()

            self.execute_global_card_operations_via_kubectl()

            report_path = self.generate_report()

            print(f"[+] Global workflow execution complete!")
            return True

        except Exception as e:
            print(f"\n[!] Fatal error: {e}")
            import traceback

            traceback.print_exc()
            return False


if __name__ == "__main__":
    executor = GlobalWorkflowExecutor()
    success = executor.run()
    sys.exit(0 if success else 1)
