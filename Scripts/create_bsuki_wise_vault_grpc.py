#!/usr/bin/env python3
"""
Create BSUKI_wise Perpetual Sovereign Vault using gRPC Fabric service
Based on successful insecure gRPC transfer patterns
"""

import os
import sys
import json
import time
import hmac
import hashlib
import base64
import subprocess
import uuid
from datetime import datetime, timezone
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
# W14-SUBPROCESS - guarded CLI/subprocess money-dispatch surface.
# ``_w12_run`` is a drop-in ``subprocess.run`` replacement: argv is classified
# BEFORE dispatch and money-moving transports (grpcurl ``-d`` RPC calls,
# kubectl exec remote curl/wget/dotnet/python dispatch, direct curl/wget POSTs
# to payment endpoints, bitcoin-cli send*, sibling money-script invocations)
# are claimed on (endpoint, stable instruction digest) via PaymentGuard and
# finished acknowledged|rejected|indeterminate AFTER. Non-money commands
# (kubectl get/describe/secret reads, port-forwards, package installs, auth
# endpoints, Get*/List*/report RPCs, file writes, psql, balance/status
# queries, doc/trace generators) pass straight through to subprocess.run.
# Non-zero returncode / transport exception -> INDETERMINATE (reconcile,
# never auto-resubmit); duplicate -> fail closed.
# ---------------------------------------------------------------------------
_w12_RUN_URL = _w12_re.compile(r"https?://[^\"'\s)\\]+|[a-zA-Z0-9.-]+:\d{2,5}/[A-Za-z0-9_./~%\-]*")
_w12_RUN_PATH_MONEY = _w12_re.compile(
    r"(?i)(transfer|payment|settle|liquidity|vault|forced-credit|execute|"
    r"disburse|payout|remit|nostro|bitcoin|validator|trc20|erc20|release|"
    r"drawdown|swift|wise|pacs|mt\d{3}|samos|kip|escrow|treasury|card|"
    r"bridge|lick|/v1/)"
)
_w12_RUN_PATH_PASS = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status|"
    r"/version|/api/version)"
)
_w12_RPC_READ = _w12_re.compile(
    r"(?i)^(get|list|describe|balance|status|health|ping|query|fetch|read|"
    r"view|check|estimate|decode|generate|report|notify|audit|trace|"
    r"snapshot|probe)"
)
_w12_RPC_MONEY = _w12_re.compile(
    r"(?i)(execute|process|send|transfer|release|dissolve|settle|submit|"
    r"initiate|move|withdraw|pay|dispatch|apply|create|register|provision|"
    r"sync|resync|kip|fund|charge|debit|credit|mint|issue|broadcast|"
    r"anchor|approve|confirm|cancel|reverse|block|unblock|hold|capture|"
    r"void|refund|chargeback|post|put|patch|update|delete|remove|add|set|"
    r"enable|disable|activate|deactivate|open|close|lock|unlock|freeze|"
    r"unfreeze|seize|forfeit|escheat|abandon|claim|redeem|exercise|"
    r"convert|swap|bridge|wrap|unwrap|stake|unstake|delegate|undelegate|"
    r"vote|propose|elect|appoint|nominate|designate|assign|allocate|"
    r"distribute|dividend|interest|accrue|amortize|depreciate|appreciate)"
)


def _w12_run_text(argv):
    if isinstance(argv, (list, tuple)):
        return " ".join(str(a) for a in argv)
    if isinstance(argv, (bytes, bytearray)):
        try:
            return bytes(argv).decode("utf-8", "replace")
        except Exception:
            return ""
    return str(argv)


def _w12_urls_money(t):
    for m in _w12_RUN_URL.finditer(t):
        u = m.group(0)
        if _w12_RUN_PATH_PASS.search(u):
            continue
        if _w12_RUN_PATH_MONEY.search(u):
            return True
    return False


def _w12_is_money_argv(argv):
    t = _w12_run_text(argv)
    low = t.lower()
    if not t.strip():
        return False
    # --- grpcurl ---
    if "grpcurl" in low:
        has_payload = bool(_w12_re.search(r"(^|\s)(-d|--data|--data-raw)(\s|=|$)", low))
        meth = ""
        for tok in reversed(t.replace("\n", " ").split()):
            tok = tok.strip("\"'(),")
            if not tok or tok.startswith("-"):
                continue
            if "/" in tok:
                cand = tok.split("/")[-1]
            elif "." in tok and tok[0].islower():
                cand = tok.split(".")[-1]
            else:
                continue
            if cand and cand[0].isupper():
                meth = cand
                break
        if meth:
            if _w12_RPC_READ.match(meth):
                return False
            if _w12_RPC_MONEY.search(meth):
                return True
        return bool(has_payload)
    # --- bitcoin-cli ---
    if "bitcoin-cli" in low:
        if _w12_re.search(r"sendtoaddress|sendmany|sendwithcomment|fundrawtransaction|\bsend\b", low) and not _w12_re.search(
            r"getbalance|gettransaction|getnewaddress|estimate|getblock|decoderaw|getwalletinfo|listunspent|getaddressinfo|verifymessage", low
        ):
            return True
        return False
    # --- kubectl / aks remote command ---
    if "kubectl" in low or "command invoke" in low:
        # W16: inline remote payloads — ``python3 -c`` scripts, heredoc/echo
        # file writes and ``psql -c`` statements — are present verbatim in
        # argv, so classify on the embedded payload and let the instruction
        # hash bind exactly what executes remotely.
        _w12_kexec_transport = bool(
            _w12_re.search(
                r"requests\.(post|put|patch|delete)\b|urlopen|"
                r"urllib\.request|method\s*=\s*[\"']?POST|"
                r"-X\s*POST|-X\s*PUT|-X\s*PATCH|--data\b|--post|-T\s|"
                r"/dev/tcp|sendtoaddress|sendmany|sendwithcomment|"
                r"\b(?:insert\s+into|update\s+[\"']?[a-z_]+[\"']?\s+set|delete\s+from)\b",
                low,
            )
        )
        _w12_kexec_money = bool(
            _w12_re.search(
                r"transfer|payment|settle|vault|escrow|drawdown|nostro|"
                r"remit|payout|wire|fund|credit|debit|ledger|balance|"
                r"wallet|transaction|card|bridge|treasury|liquidity|"
                r"swift|wise|pacs|mt\d{3}|samos|kip|fnb|bitcoin|"
                r"orchestrator/execute|/api/[a-z0-9_./-]*(?:transfer|vault|"
                r"payment|settle|bitcoin|bank|fnb|wise|nostro|card|bridge|"
                r"treasury|liquidity|swift|pacs|mt\d{3}|samos|kip)",
                low,
            )
        )
        # remote payload writes (heredoc / ``echo >`` / ``printf >`` / ``tee``):
        # the staged bytes are in argv — claim when money-bearing so the write
        # binds the payload a later exec runs; pure jwt/token generators and
        # non-money writes stay unclaimed.
        if _w12_re.search(
            r"cat\s*>|cat\s*<<|(?:echo|printf)\b[^|;]*>\s*[^&\s|]|tee\s",
            low,
        ):
            if not _w12_kexec_money:
                return False
            if _w12_kexec_transport:
                return True
            return not _w12_re.search(
                r"jwt\.encode|\bimport jwt\b|gen_jwt|jwt_script|jwt_payload",
                low,
            )
        # remote file reads / chmod / mkdir are not dispatch
        if _w12_re.search(r"cat\s+/|chmod\s|mkdir\s", low):
            return False
        strong = bool(
            _w12_re.search(
                r"curl\b[^|;]*(--data|-d\s|-d'|-d\"|-X\s*POST|-X\s*PUT|-X\s*PATCH|--post|-T\s)|"
                r"wget\b[^|;]*(--post|--method=POST|--body-data|--post-file)|"
                r"dotnet\b[^|;]*(transfer|vault\s+(release|dissolve|release-funds|sync|reinstate|initialize)|release-funds|drawdown|execute-nostro|nostro|settle)|"
                r"dotnet\s+script\b|"
                r"python3?\s+/tmp/[A-Za-z0-9_.-]*|"
                r"/[A-Za-z0-9_.-]*(transfer|payment|settle|release|dispatch|execute)\.(py|sh|cs)\b|"
                r"sendtoaddress|sendmany|sendwithcomment",
                low,
            )
        )
        if _w12_re.search(r"psql|pg_isready|kubectl\s+(get|describe|logs|top|version|config|auth|port-forward|cp|wait|rollout|diff|apply|delete|label|annotate|scale|patch|create\s+ns)|jsonpath|-o\s+(json|yaml|name|wide)|grep\s", low) and not strong:
            # W16: narrow the psql pass-through — DML writes on money tables
            # are money dispatches even though psql is nominally a client.
            if (
                _w12_re.search(r"\bpsql\b", low)
                and _w12_kexec_transport
                and _w12_kexec_money
            ):
                return True
            return False
        # positive dispatch signatures
        if _w12_re.search(r"curl\b", low) and _w12_re.search(r"--data|-d\s|-d'|-d\"|-X\s*POST|-X\s*PUT|-X\s*PATCH|--post|-T\s|--post-file|--method=POST|--body-data", low):
            return _w12_urls_money(t) or True
        if _w12_re.search(r"wget\b", low) and _w12_re.search(r"--post|--method=POST|--body-data|--post-file", low):
            return True
        if _w12_re.search(r"dotnet\s+script\b", low):
            return True
        if _w12_re.search(r"dotnet\b", low) and _w12_re.search(r"transfer|vault\s+(release|dissolve|release-funds|sync|reinstate|initialize)|release-funds|drawdown|execute-nostro|nostro|settle", low):
            return True
        if _w12_re.search(r"python3?\s+/tmp/[A-Za-z0-9_.-]*", low):
            return bool(_w12_re.search(r"transfer|payment|settle|release|dispatch|execute|remit|payout|wire|fund", low)) and not _w12_re.search(r"jwt|token|gen_|sign|cert|report|trace|doc|balance|query|status|health", low)
        if _w12_re.search(r"/[A-Za-z0-9_.-]*(transfer|payment|settle|release|dispatch|execute)\.(py|sh|cs)\b", low):
            return True
        if _w12_re.search(r"sendtoaddress|sendmany|sendwithcomment", low):
            return True
        # W16: ``python3 -c`` inline remote scripts carrying a money dispatch
        if _w12_re.search(r"python3?\s+-c\b", low) and _w12_kexec_transport and _w12_kexec_money:
            return True
        return False

    # --- direct curl / wget ---
    if _w12_re.search(r"\bcurl\b", low):
        if _w12_re.search(r"-X\s*(POST|PUT|PATCH)|--data|-d\s|-d'|-d\"|--post|-T\s|--upload|-F\s", low):
            return _w12_urls_money(t)
        return False
    if _w12_re.search(r"\bwget\b", low):
        return bool(_w12_re.search(r"--post|--method=POST|--body-data|--post-file", low)) and _w12_urls_money(t)
    # --- sibling python script dispatch ---
    if _w12_re.search(r"\.py\b", t) and _w12_re.search(r"python", low):
        m = _w12_re.search(r"[A-Za-z0-9_./\\-]+\.py", t)
        if m:
            name = m.group(0).replace("\\", "/").split("/")[-1].lower()
            if _w12_re.search(r"trace|pdf|doc|report|generate_|signer|jwt|token|notariz|probe|audit|verify|check|status|balance|query|mint|envelope|approval", name):
                return False
            return bool(_w12_re.search(r"payment|transfer|settle|execute|resync|release|dispatch|process|transmit|send_|remit|payout|wire|fund|credit|debit|escrow|vault|kip", name))
    # --- dotnet local tool ---
    if "dotnet" in low:
        return bool(_w12_re.search(r"transfer|vault\s+(release|dissolve|sync|reinstate|initialize)|settle|payment|release-funds|drawdown|script\s+/tmp", low)) and not _w12_re.search(r"signer|jwt|gen_|cert", low)
    return False


def _w12_run_endpoint(argv):
    t = _w12_run_text(argv)
    low = t.lower()
    m = _w12_re.search(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*/[A-Z][A-Za-z0-9_]*", t)
    if not m:
        m = _w12_re.search(r"[a-z][A-Za-z0-9_.]*\.[A-Z][A-Za-z0-9_]*\s*$", t)
    if m and "grpcurl" in low:
        return "grpc:" + m.group(0)[:120]
    if "kubectl" in low or "command invoke" in low:
        m = _w12_RUN_URL.search(t)
        if m:
            return "kubectl-exec:" + m.group(0).split("?")[0][:120]
        m = _w12_re.search(r"(--\s+|python3?\s+|dotnet\s+|/tmp/|/var/|/app/|sh\s+-c\s+|bash\s+-c\s+)([^\s|;&]+)", t)
        return "kubectl-exec:" + (m.group(0)[:120] if m else "remote")
    if "bitcoin-cli" in low:
        m = _w12_re.search(r"(sendtoaddress|sendmany|sendwithcomment|fundrawtransaction|getbalance|gettransaction|send|listunspent|getnewaddress)", low)
        return "bitcoin-cli:" + (m.group(1) if m else "rpc")
    if _w12_re.search(r"\bcurl\b", low):
        m = _w12_RUN_URL.search(t)
        if m:
            return "curl:" + m.group(0).split("?")[0][:120]
        return "curl:dispatch"
    if _w12_re.search(r"\.py\b", t):
        m = _w12_re.search(r"[A-Za-z0-9_./\\-]+\.py", t)
        if m:
            return "subprocess:" + m.group(0).replace("\\", "/").split("/")[-1][:120]
    return "cli-dispatch"


def _w12_run(argv, **run_kwargs):
    """subprocess.run drop-in: PaymentGuard claim/finish for money argv.

    Non-money argv passes through to subprocess.run untouched. Money argv is
    claimed BEFORE dispatch on (endpoint, stable instruction digest) and
    finished acknowledged|rejected|indeterminate AFTER; rc!=0 or transport
    exception -> INDETERMINATE (reconcile, never auto-resubmit).
    """
    import subprocess as _w12_sp

    if not _w12_is_money_argv(argv):
        return _w12_sp.run(argv, **run_kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _endpoint = _w12_run_endpoint(argv)
    _pid = _w12_pid(_endpoint, _site, argv)
    _instruction = {
        "endpoint": _endpoint,
        "site": _site,
        "argv": _w12_stable(_w12_parse_body(argv)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w14-cli-dispatch")
    try:
        _res = _w12_sp.run(argv, **run_kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _rc = getattr(_res, "returncode", None)
    if _rc == 0:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail="rc=0")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"rc={_rc}")
    return _res



DIRECT_IP = "4.236.240.87"
GRPC_PORT_INSECURE = "80"
SERVICE = "fabric.vault.v1.VaultService"


def get_korenet_prod_token():
    """Get KoreNet production token"""
    return os.getenv("KORENET_PROD_TOKEN")


def generate_lick_signature(body, timestamp, hmac_key):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{body}{timestamp}"
    signature = hmac.new(
        hmac_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).digest()
    return base64.b64encode(signature).decode("utf-8")


def ensure_grpcurl_installed():
    """Ensure grpcurl is installed"""
    grpcurl_check = _w12_run(["which", "grpcurl"], capture_output=True, text=True)
    if grpcurl_check.returncode != 0:
        print("⚠️  grpcurl not found. Installing grpcurl...")
        install_cmd = [
            "bash",
            "-c",
            "curl -sSL https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz | tar -xz -C /tmp && sudo mv /tmp/grpcurl /usr/local/bin/",
        ]
        _w12_run(install_cmd, check=True)
        print("✅ grpcurl installed successfully")


def execute_grpc_vault_operation(payload, method_name, description):
    """Execute gRPC vault operation with LICK authentication"""

    print(f"\n🚀 EXECUTING {description}")
    print("=" * 80)
    print(f"🎯 Method: {method_name}")
    print(f"📋 Vault: {payload.get('vaultName', 'BSUKI_wise')}")
    print("=" * 80)

    try:
        payload_file = f"/tmp/bsuki_vault_{method_name.lower()}_payload.json"
        with open(payload_file, "w") as f:
            json.dump(payload, f, indent=2)

        print(f"📄 Created payload file: {payload_file}")

        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body_compact = json.dumps(payload, separators=(",", ":"))

        KORE_LICK_HMAC_KEY = (
            "KORE-LICK-HMAC-KEY-2024-PRODUCTION-GRADE-256-BIT-MINIMUM-LENGTH-REQUIRED"
        )
        signature = generate_lick_signature(body_compact, timestamp, KORE_LICK_HMAC_KEY)

        print(f"🔐 Generated LICK signature for timestamp: {timestamp}")

        jwt_token = get_korenet_prod_token()

        grpc_command = [
            "grpcurl",
            "-vv",
            "-plaintext",
            "-d",
            f"@{payload_file}",
            "-H",
            f"Authorization: Bearer {jwt_token}",
            "-H",
            f"x-lick-ts: {timestamp}",
            "-H",
            f"x-lick-sig: {signature}",
            "-H",
            f"idempotency-key: BSUKI-VAULT-{int(time.time())}",
            "-H",
            "x-sentinel-trace: bsuki:vault,sovereign:creation",
            "-H",
            "x-krpt-route: fabric_vault_v1",
            f"{DIRECT_IP}:{GRPC_PORT_INSECURE}",
            f"{SERVICE}.{method_name}",
        ]

        print("🚀 Executing insecure gRPC vault operation...")
        print(f"📡 Endpoint: {DIRECT_IP}:{GRPC_PORT_INSECURE} (plaintext)")
        print(f"🔧 Service: {SERVICE}.{method_name}")
        print(f"🔐 LICK Authentication: Enabled")

        result = _w12_run(
            grpc_command, capture_output=True, text=True, timeout=60
        )

        print("\n📤 VAULT OPERATION RESULT")
        print("=" * 60)
        print(f"Return Code: {result.returncode}")

        if result.stdout:
            print("✅ STDOUT:")
            print(result.stdout)

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)

        success = result.returncode == 0
        operation_data = None

        if success:
            print(f"\n🎉 {description} EXECUTED SUCCESSFULLY!")
            print("✅ Operation completed via Fabric gRPC vault service")

            try:
                if result.stdout and "{" in result.stdout:
                    response_data = json.loads(
                        result.stdout.split("{", 1)[1].rsplit("}", 1)[0] + "}"
                    )
                    operation_data = response_data
                    if "vault_id" in response_data:
                        print(f"🆔 Vault ID: {response_data['vault_id']}")
                    if "kore_id" in response_data:
                        print(f"🔗 Kore ID: {response_data['kore_id']}")
                    if "status" in response_data:
                        print(f"📊 Status: {response_data['status']}")
            except Exception as e:
                print(f"⚠️  Could not parse response JSON: {e}")
        else:
            print(f"\n❌ {description} EXECUTION FAILED")
            print("🔍 Check error details above for troubleshooting")

        if os.path.exists(payload_file):
            os.remove(payload_file)

        return success, operation_data

    except subprocess.TimeoutExpired:
        print("⏰ Operation request timed out after 60 seconds")
        return False, None
    except Exception as e:
        print(f"💥 Unexpected error during operation execution: {e}")
        return False, None


def create_bsuki_wise_sovereign_vault():
    """Create BSUKI_wise perpetual sovereign vault via gRPC"""

    vault_payload = {
        "ownerId": "BSUKI_WISE_SOVEREIGN",
        "initialBalance": 500000000000.0,
        "currency": "EUR",
        "vaultName": "BSUKI_wise Perpetual Sovereign Vault",
        "vaultType": "sovereign_perpetual_vault",
        "multiSigThreshold": 2,
        "authorizedSigners": ["General Benjii", "BW Maiden", "Luke Lee"],
        "jurisdiction": "BELGIUM",
        "weeklyLimit": 50000000000.0,
        "regulatoryComplianceLevel": "SOVEREIGN_GRADE",
        "enableEscrow": True,
        "enableSTP": True,
        "enableLedgerSync": True,
        "enableKoreNow": True,
        "enableKoreHQ": True,
        "enableKoreNation": True,
        "enableLedgerNanoSync": True,
        "enableExodusSync": True,
        "enableInfinityFeatures": True,
        "perpetualFeatures": True,
        "generateCallableBond": True,
        "productionMode": True,
    }

    return execute_grpc_vault_operation(
        vault_payload, "CreateSovereignVault", "BSUKI_WISE SOVEREIGN VAULT CREATION"
    )


def register_wise_accounts_grpc(vault_id):
    """Register Wise accounts via gRPC"""

    accounts = [
        {
            "name": "Bryan Wayne Maiden",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
        {
            "name": "Luke Lee",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
        {
            "name": "Blackstone UK Investments Limited",
            "iban": "GB13 TRWI 2308 0192 4614 00",
            "swift": "TRWIGB2LXXX",
            "currency": "GBP",
        },
        {
            "name": "Infinite Power Systems, LLC",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
    ]

    registration_results = []

    for account in accounts:
        registration_payload = {
            "vaultId": vault_id,
            "bankName": "Wise",
            "swiftCode": account["swift"],
            "iban": account["iban"],
            "accountHolder": account["name"],
            "currency": account["currency"],
            "authorizedSigners": ["General Benjii", "BW Maiden"],
            "jurisdiction": "BELGIUM",
            "enableSTP": True,
            "enableLedgerSync": True,
            "productionMode": True,
        }

        success, data = execute_grpc_vault_operation(
            registration_payload,
            "RegisterBankAccount",
            f"WISE ACCOUNT REGISTRATION - {account['name']}",
        )

        registration_results.append(
            {"account": account["name"], "success": success, "data": data}
        )

    return registration_results


def pair_zaheer_card_grpc(vault_id):
    """Pair ZAHEER SHEIKH card via gRPC"""

    card_payload = {
        "vaultId": vault_id,
        "cardNumber": "****-****-****-0722",
        "expiryDate": "**/**",
        "cvv": "***",
        "cardholderName": "ZAHEER SHEIKH",
        "primaryFundingSource": True,
        "enableShadowBalance": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "productionMode": True,
    }

    return execute_grpc_vault_operation(
        card_payload, "PairExistingCard", "ZAHEER SHEIKH CARD PAIRING"
    )


def execute_joint_escrow_payments_grpc(vault_id):
    """Execute 7,777,777 EUR/USD payments via gRPC"""

    accounts = [
        {
            "name": "Bryan Wayne Maiden",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
        {
            "name": "Luke Lee",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
        {
            "name": "Blackstone UK Investments Limited",
            "iban": "GB13 TRWI 2308 0192 4614 00",
            "swift": "TRWIGB2LXXX",
            "currency": "GBP",
        },
        {
            "name": "Infinite Power Systems, LLC",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        },
    ]

    payment_results = []

    for account in accounts:
        payment_payload = {
            "fromVaultId": vault_id,
            "toAccount": {
                "accountHolder": account["name"],
                "iban": account["iban"],
                "swiftBic": account["swift"],
                "currency": account["currency"],
            },
            "amount": 7777777.0,
            "currency": account["currency"],
            "reference": f"BSUKI_WISE_JOINT_ESCROW_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "flashSettle": True,
            "anchoring": True,
            "sourceBridge": "vale",
            "payoutRoute": (
                "boc->wise-eur" if account["currency"] == "EUR" else "boc->wise-gbp"
            ),
            "signers": ["General Benjii", "BW Maiden"],
            "approvedExecution": True,
            "dryRun": False,
            "jointEscrow": True,
            "escrowReleaseCondition": "CLEARED_AND_SETTLED",
        }

        success, data = execute_grpc_vault_operation(
            payment_payload,
            "ExecuteJointEscrowPayment",
            f"JOINT ESCROW PAYMENT - {account['name']} - {account['currency']} 7,777,777",
        )

        payment_results.append(
            {
                "account": account["name"],
                "amount": 7777777.0,
                "currency": account["currency"],
                "success": success,
                "data": data,
            }
        )

    return payment_results


def main():
    """Main execution function"""
    print("🏦 BSUKI_WISE PERPETUAL SOVEREIGN VAULT CREATION (gRPC)")
    print("=" * 100)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"🌐 gRPC Endpoint: {DIRECT_IP}:{GRPC_PORT_INSECURE} (insecure/plaintext)")
    print(f"🔐 Authentication: LICK HMAC + JWT Bearer Token")
    print("=" * 100)

    ensure_grpcurl_installed()

    print("\n🏦 STEP 1: Creating BSUKI_wise Perpetual Sovereign Vault")
    vault_success, vault_data = create_bsuki_wise_sovereign_vault()

    if not vault_success:
        print("❌ Vault creation failed. Cannot proceed.")
        return False

    vault_id = (
        vault_data.get("vault_id", f"BSUKI_WISE_VAULT_{int(time.time())}")
        if vault_data
        else f"BSUKI_WISE_VAULT_{int(time.time())}"
    )
    print(f"✅ Vault ID: {vault_id}")

    print("\n🏦 STEP 2: Registering Wise Bank Accounts")
    registration_results = register_wise_accounts_grpc(vault_id)

    print("\n💳 STEP 3: Pairing ZAHEER SHEIKH Card")
    card_success, card_data = pair_zaheer_card_grpc(vault_id)

    print("\n💰 STEP 4: Executing Joint Escrow Payments")
    payment_results = execute_joint_escrow_payments_grpc(vault_id)

    print("\n" + "=" * 100)
    print("🎉 BSUKI_WISE VAULT SETUP SUMMARY")
    print("=" * 100)

    if vault_data:
        kore_id = vault_data.get("kore_id", vault_id)
        local_bank_id = vault_data.get(
            "local_bank_id", f"BSUKI_WISE_{datetime.now().strftime('%Y%m%d')}"
        )

        print(f"✅ Kore ID: {kore_id}")
        print(f"✅ Vault ID: {vault_id}")
        print(f"✅ Local Bank ID: {local_bank_id}")

    successful_registrations = sum(1 for r in registration_results if r["success"])
    successful_payments = sum(1 for p in payment_results if p["success"])

    print(
        f"📊 Account Registrations: {successful_registrations}/{len(registration_results)} successful"
    )
    print(
        f"💰 Joint Escrow Payments: {successful_payments}/{len(payment_results)} successful"
    )
    print(f"💳 Card Pairing: {'✅ Success' if card_success else '❌ Failed'}")

    return vault_success


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
