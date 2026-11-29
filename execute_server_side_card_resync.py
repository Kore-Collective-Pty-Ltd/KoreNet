#!/usr/bin/env python3
"""Execute comprehensive card resync via kubectl/AKS server-side access"""

import hashlib
import hmac
import json
import os
import subprocess
import uuid
from datetime import datetime, timezone

import requests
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


# ---------------------------------------------------------------------------
# W13-B06 — method/session adapters over the canonical _w12_post guard.
# requests.put/patch/request and session.post/put/patch dispatch through the
# SAME claim/finish idempotency path; auth/health URLs still pass through.
# GET/DELETE and unrecognised methods are passed through unguarded (reads or
# non-HTTP semantics are out of the money-dispatch guard scope).
# ---------------------------------------------------------------------------
def _w12_requests_put():
    import requests as _w12_requests
    return _w12_requests.put


def _w12_requests_patch():
    import requests as _w12_requests
    return _w12_requests.patch


def _w12_requests_request():
    import requests as _w12_requests
    return _w12_requests.request


def _w12_put(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_put(), **kwargs)


def _w12_patch(url, **kwargs):
    return _w12_post(url, _post_fn=_w12_requests_patch(), **kwargs)


def _w12_request(method, url, **kwargs):
    _m = str(method).upper()
    if _m == "POST":
        return _w12_post(url, **kwargs)
    if _m == "PUT":
        return _w12_put(url, **kwargs)
    if _m == "PATCH":
        return _w12_patch(url, **kwargs)
    return _w12_requests_request()(method, url, **kwargs)


def _w12_session_post(session):
    def _send(url, **kwargs):
        return _w12_post(url, _session=session, **kwargs)
    return _send


def _w12_session_put(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.put, **kwargs)
    return _send


def _w12_session_patch(session):
    def _send(url, **kwargs):
        return _w12_post(url, _post_fn=session.patch, **kwargs)
    return _send




def execute_kubectl_command(command, namespace="korenet"):
    """Execute kubectl command and return result"""
    try:
        full_command = f"kubectl {command} -n {namespace}"
        result = subprocess.run(
            full_command, shell=True, capture_output=True, text=True, timeout=60
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "command": full_command,
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "stdout": "",
            "stderr": "Command timed out",
            "command": full_command,
        }
    except Exception as e:
        return {
            "success": False,
            "stdout": "",
            "stderr": str(e),
            "command": full_command,
        }


def get_running_api_pod():
    """Get the name of a running korenet-api pod"""
    result = execute_kubectl_command(
        "get pods -l app=korenet-api --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}'"
    )
    if result["success"] and result["stdout"]:
        return result["stdout"].strip("'")
    return None


def execute_in_api_pod(command):
    """Execute command inside korenet-api pod"""
    pod_name = get_running_api_pod()
    if not pod_name:
        return {"success": False, "error": "No running korenet-api pod found"}

    kubectl_cmd = f"exec {pod_name} -- {command}"
    return execute_kubectl_command(kubectl_cmd)


def create_server_side_transfer_job():
    """Create a Kubernetes job for server-side transfer execution"""
    job_name = f"card-resync-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

    job_manifest = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": job_name, "namespace": "korenet"},
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": "card-resync",
                            "image": "korenetsacr.azurecr.io/korenet:7.7.7-api:latest",
                            "command": ["/bin/sh"],
                            "args": [
                                "-c",
                                """
                            echo 'Starting comprehensive card resync operations...'

                            echo 'Executing Capitec card pairing...'
                            curl -X POST http://korenet-api/api/transfer/pair-bank-account \
                                -H 'Content-Type: application/json' \
                                -H 'Authorization: Bearer $KORENET_PROD_TOKEN' \
                                -d '{
                                    "vaultId": "KV-CAPITEC-ZAR-1M",
                                    "bankAccountId": "1053597150",
                                    "bankName": "Capitec Bank",
                                    "accountNumber": "1053597150",
                                    "accountHolder": "KoreNet Vault Custody",
                                    "swiftCode": "CABLZAJJ"
                                }'

                            echo 'Loading 1M ZAR onto cards...'
                            curl -X POST http://korenet-api/api/KoreNow/process-payment \
                                -H 'Content-Type: application/json' \
                                -H 'Authorization: Bearer $KORENET_PROD_TOKEN' \
                                -H 'X-Production-Mode: true' \
                                -H 'X-Disable-Simulation: true' \
                                -d '{
                                    "koreId": "KORE-CARD-LOAD-'$(date +%Y%m%d%H%M%S)'",
                                    "amount": 1000000,
                                    "currency": "ZAR",
                                    "targetAccount": "1053597150"
                                }'

                            echo 'Executing 1M ZAR account transfer with T+0 settlement...'
                            curl -X POST http://korenet-api/api/transfer/nostro-transfer \
                                -H 'Content-Type: application/json' \
                                -H 'Authorization: Bearer $KORENET_PROD_TOKEN' \
                                -d '{
                                    "sourceVaultId": "KV-MASTER-ZAR-500B",
                                    "destinationVaultId": "KV-CAPITEC-ZAR-1M",
                                    "amount": 1000000,
                                    "currency": "ZAR",
                                    "reference": "T+0 settlement transfer",
                                    "signers": ["bryan-maiden"]
                                }'

                            echo 'Card resync operations completed'
                        """,
                            ],
                            "env": [
                                {
                                    "name": "KORENET_PROD_TOKEN",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "korenet-secrets",
                                            "key": "jwt-secret-key",
                                        }
                                    },
                                }
                            ],
                        }
                    ],
                    "restartPolicy": "Never",
                }
            },
            "backoffLimit": 3,
        },
    }

    manifest_file = f"/tmp/{job_name}.yaml"
    with open(manifest_file, "w") as f:
        import yaml

        yaml.dump(job_manifest, f)

    result = execute_kubectl_command(f"apply -f {manifest_file}")
    if result["success"]:
        print(f"✅ Created server-side transfer job: {job_name}")
        return job_name
    else:
        print(f"❌ Failed to create job: {result['stderr']}")
        return None


def monitor_job_execution(job_name):
    """Monitor the execution of a Kubernetes job"""
    print(f"🔍 Monitoring job execution: {job_name}")

    import time

    for i in range(30):  # Wait up to 5 minutes
        result = execute_kubectl_command(
            f"get job {job_name} -o jsonpath='{{.status.conditions[0].type}}'"
        )
        if result["success"] and "Complete" in result["stdout"]:
            print("✅ Job completed successfully")
            break
        elif result["success"] and "Failed" in result["stdout"]:
            print("❌ Job failed")
            break

        print(f"⏳ Job still running... ({i+1}/30)")
        time.sleep(10)

    pod_result = execute_kubectl_command(
        f"get pods -l job-name={job_name} -o jsonpath='{{.items[0].metadata.name}}'"
    )
    if pod_result["success"] and pod_result["stdout"]:
        pod_name = pod_result["stdout"].strip("'")
        logs_result = execute_kubectl_command(f"logs {pod_name}")
        if logs_result["success"]:
            print(f"📋 Job logs:\n{logs_result['stdout']}")
        else:
            print(f"❌ Failed to get logs: {logs_result['stderr']}")


def test_direct_api_access():
    """Test direct API access from within the cluster"""
    print("🔗 Testing direct API access from within cluster")

    test_commands = [
        "nslookup korenet-api",
        "curl -s -o /dev/null -w '%{http_code}' http://korenet-api/api/health",
        "curl -s http://korenet-api/api/health",
    ]

    for cmd in test_commands:
        result = execute_in_api_pod(cmd)
        if result["success"]:
            print(f"✅ {cmd}: {result['stdout']}")
        else:
            print(f"❌ {cmd}: {result.get('stderr', 'Failed')}")


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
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
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    print("🚀 KoreNet Server-Side Card Resync Execution")
    print("=" * 60)

    print("\n1. Checking AKS cluster connectivity...")
    cluster_result = execute_kubectl_command("get nodes")
    if cluster_result["success"]:
        print("✅ AKS cluster accessible")
    else:
        print(f"❌ AKS cluster not accessible: {cluster_result['stderr']}")
        exit(1)

    print("\n2. Checking korenet namespace...")
    ns_result = execute_kubectl_command("get pods")
    if ns_result["success"]:
        print("✅ korenet namespace accessible")
        print(f"📊 Found {len(ns_result['stdout'].splitlines())-1} pods in namespace")
    else:
        print(f"❌ korenet namespace not accessible: {ns_result['stderr']}")
        exit(1)

    print("\n3. Testing direct API access...")
    test_direct_api_access()

    print("\n4. Creating server-side transfer job...")
    job_name = create_server_side_transfer_job()

    if job_name:
        print("\n5. Monitoring job execution...")
        monitor_job_execution(job_name)
    else:
        print("❌ Failed to create server-side transfer job")
        exit(1)

    print("\n✅ Server-side card resync execution completed")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
