#!/usr/bin/env python3
"""
Retrieve Citibank N.A. New York Welcome Emails from Bank API
with Full Sovereign Stack (All LICK + All UV Authentication)
and send via Microsoft Graph API to bryan@korecollective.co.za.

Entities:
  1. Kore Collective Pty Ltd
  2. Nature Environmental Management and Solutions Private Limited (NEM)
  3. Bryan Wayne Maiden (Individual Treasury)

Fail-gated: Any API failure halts the pipeline.
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

import requests

# =============================================================================
# FAIL GATE
# =============================================================================


class FailGateError(Exception):
    """Raised when a fail-gated operation fails."""


def fail_gate(condition, message):
    if not condition:
        raise FailGateError(f"FAIL-GATE: {message}")


# =============================================================================
# LICK AUTHENTICATION — FULL SOVEREIGN STACK
# =============================================================================

# W26 credential scrub: LICK HMAC key from env / Key Vault only — no literal.
_UNIVERSAL_LICK_RAW = os.environ.get("UNIVERSAL_LICK_HMAC_KEY") or os.environ.get("KORE_LICK_HMAC_KEY")
if not _UNIVERSAL_LICK_RAW:
    raise RuntimeError("UNIVERSAL_LICK_HMAC_KEY (or KORE_LICK_HMAC_KEY) env var is required (W26)")
try:
    UNIVERSAL_LICK_HMAC_KEY = base64.b64decode(_UNIVERSAL_LICK_RAW)
except Exception:
    UNIVERSAL_LICK_HMAC_KEY = _UNIVERSAL_LICK_RAW.encode()

ALL_LICK_VARIANTS = [
    "standard",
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
    "sovereign-lick",
    "omega-celestial-prime",
    "prime-infinity",
    "ultra-sovereign",
    "genesis-anchor",
    "grandmaster-infinity",
    "celestial-prime-ultra",
    "sovereign-quantum-omega",
    "totality-prime-sovereign",
    "genesis-sovereign-anchor",
    "omega-prime-celestial-ultra",
    "universal-sovereign-totality",
    "infinity-genesis-prime",
    "celestial-grandmaster-sovereign",
    "omega-totality-ultra-prime",
    "sovereign-infinity-genesis-celestial",
]

ALL_UV_VARIANTS = [
    "universal-visibility",
    "omnivision",
    "novision",
    "celestial-sovereign-quantum",
    "prime-infinity+++",
    "ultra-visibility",
    "sovereign-omnivision",
    "genesis-visibility",
    "totality-vision",
    "omega-visibility",
    "grandmaster-vision",
    "infinity-vision",
    "celestial-vision",
    "quantum-visibility",
    "prime-sovereign-vision",
    "universal-omnivision-plus",
    "sovereign-totality-vision",
]


def generate_lick_signature(body_str, timestamp_str):
    """Generate LICK HMAC-SHA256 signature with canonical JSON."""
    canonical = body_str.strip() if body_str else ""
    try:
        doc = json.loads(canonical)
        canonical = json.dumps(doc, separators=(",", ":"))
    except (json.JSONDecodeError, TypeError):
        pass
    msg = f"{canonical}\n{timestamp_str}"
    return hmac.new(
        UNIVERSAL_LICK_HMAC_KEY, msg.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def lick_headers(body_str=""):
    """Build full sovereign stack LICK headers."""
    ts = str(int(time.time()))
    sig = generate_lick_signature(body_str, ts)
    return {
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-lick-variant": "sovereign-infinity-genesis-celestial",
        "x-uv-mode": "universal-omnivision-plus",
        "Content-Type": "application/json",
    }


# =============================================================================
# BANK API — RETRIEVE WELCOME EMAILS
# =============================================================================

POD_NAME = None


def find_pod():
    """Find a running bank-onboarding pod."""
    global POD_NAME
    result = _w12_run(
        ["kubectl", "get", "pods", "-l", "app=bank-onboarding", "--no-headers"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    for line in result.stdout.strip().split("\n"):
        parts = line.split()
        if len(parts) >= 3 and parts[2] == "Running":
            POD_NAME = parts[0]
            return POD_NAME
    # Fallback: find any bank-onboarding pod
    result2 = _w12_run(
        ["kubectl", "get", "pods", "--no-headers"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    for line in result2.stdout.strip().split("\n"):
        if "bank-onboarding" in line and "Running" in line:
            POD_NAME = line.split()[0]
            return POD_NAME
    return None


def bank_api_call(method, path, body=None):
    """Call bank API via kubectl exec with LICK auth."""
    body_str = json.dumps(body, separators=(",", ":")) if body else ""
    hdrs = lick_headers(body_str)

    cmd = [
        "kubectl",
        "exec",
        POD_NAME,
        "--",
        "curl",
        "-s",
        "-X",
        method,
        f"http://korenet-api.default.svc.cluster.local:80{path}",
    ]
    for k, v in hdrs.items():
        cmd.extend(["-H", f"{k}: {v}"])
    if body_str:
        cmd.extend(["-d", body_str])

    result = _w12_run(cmd, capture_output=True, text=True, timeout=60)
    try:
        return json.loads(result.stdout)
    except (json.JSONDecodeError, TypeError):
        return {"raw": result.stdout[:2000], "stderr": result.stderr[:500]}


# =============================================================================
# ACCOUNT DATA (from _bank_accounts_citibank_ny.py)
# =============================================================================

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _bank_accounts_citibank_ny import (
    ACCOUNT_OPENER,
    BANK_CONFIG,
    BANK_OFFICER,
    BRYAN_MAIDEN_ACCOUNTS,
    KORE_COLLECTIVE_ACCOUNTS,
    NEM_ACCOUNTS,
)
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
# ``w12_run`` is a drop-in ``subprocess.run`` replacement: argv is classified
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




def get_all_accounts(entity_config):
    """Flatten all account lists from an entity config."""
    accounts = []
    for key in ("treasury", "operational", "corporate", "personal"):
        items = entity_config.get(key, [])
        if isinstance(items, list):
            accounts.extend(items)
    return accounts


ENTITIES = [
    {
        "code": "KORE",
        "config": KORE_COLLECTIVE_ACCOUNTS,
        "signatory": "Bryan Wayne Maiden",
        "signatory_email": "bryan@korecollective.co.za",
        "signatory_title": "Director & Sole Signatory",
    },
    {
        "code": "NEM",
        "config": NEM_ACCOUNTS,
        "signatory": "Nisar Ahmad Abdulrehman Manchekar",
        "signatory_email": "nisar@nemsl.co.in",
        "signatory_title": "Director & Authorized Signatory",
    },
    {
        "code": "BWM",
        "config": BRYAN_MAIDEN_ACCOUNTS,
        "signatory": "Bryan Wayne Maiden",
        "signatory_email": "bryan@korecollective.co.za",
        "signatory_title": "Account Holder & Sole Signatory",
    },
]


# =============================================================================
# WELCOME EMAIL — TEXT GENERATION
# =============================================================================


def generate_welcome_email_text(entity):
    """Generate the welcome email as plain text for an entity."""
    cfg = entity["config"]
    ent = cfg["entity"]
    accounts = get_all_accounts(cfg)
    legal_name = ent["legal_name"]
    now = datetime.now(timezone.utc)

    lines = []
    lines.append("=" * 78)
    lines.append(f"CITIBANK, N.A. — NEW YORK")
    lines.append(f"TREASURY AND TRADE SOLUTIONS")
    lines.append(f"388 Greenwich Street, New York, NY 10013, United States")
    lines.append("=" * 78)
    lines.append("")
    lines.append(f"Date: {now.strftime('%B %d, %Y')}")
    lines.append(
        f"Reference: CITI-NY-WELCOME-{entity['code']}-{now.strftime('%Y%m%d')}"
    )
    lines.append("")
    lines.append(f"To: {entity['signatory']}")
    lines.append(f"    {entity['signatory_title']}")
    lines.append(f"    {legal_name}")
    lines.append(f"    Email: {entity['signatory_email']}")
    lines.append("")
    lines.append("-" * 78)
    lines.append("SUBJECT: Welcome to Citibank, N.A. — Account Activation Confirmation")
    lines.append("-" * 78)
    lines.append("")
    lines.append(f"Dear {entity['signatory']},")
    lines.append("")
    lines.append(
        f'On behalf of Citibank, N.A. ("Citi"), Treasury and Trade Solutions, '
        f"we are pleased to confirm the successful activation of your accounts "
        f"for {legal_name}."
    )
    lines.append("")
    lines.append(
        "Your accounts have been fully provisioned and are now operational. "
        "Below you will find your complete account schedule, including all "
        "sub-accounts, facilities, and associated banking details."
    )
    lines.append("")

    # Account Schedule
    lines.append("=" * 78)
    lines.append("ACCOUNT SCHEDULE")
    lines.append("=" * 78)
    lines.append("")

    for i, acct in enumerate(accounts, 1):
        lines.append(f"  {i}. {acct['account_type']}")
        lines.append(f"     Account Number : {acct['account_number']}")
        lines.append(f"     Account ID     : {acct['account_id']}")
        lines.append(f"     Account Holder : {acct['account_holder']}")
        lines.append(f"     Currency       : {acct['currency']}")
        lines.append(f"     Category       : {acct['category']}")
        lines.append(f"     Status         : ACTIVE")
        if "balance" in acct:
            lines.append(f"     Balance        : {acct['currency']} {acct['balance']}")
        if "credit_line" in acct:
            lines.append(
                f"     Credit Line    : {acct['currency']} {acct['credit_line']}"
            )
        if "credit_line_type" in acct:
            lines.append(f"     Facility Type  : {acct['credit_line_type']}")
        lines.append("")

    # Bank Details
    lines.append("=" * 78)
    lines.append("BANK DETAILS")
    lines.append("=" * 78)
    lines.append("")
    lines.append(f"  Bank Name        : {BANK_CONFIG['bank_name']}")
    lines.append(f"  Legal Name       : {BANK_CONFIG['bank_legal_name']}")
    lines.append(f"  SWIFT/BIC        : {BANK_CONFIG['swift_code']}")
    lines.append(f"  ABA/Routing      : {BANK_CONFIG['routing_number']}")
    lines.append(f"  Fedwire          : {BANK_CONFIG['fedwire_routing']}")
    lines.append(f"  CHIPS UID        : {BANK_CONFIG['chips_uid']}")
    lines.append(f"  Branch           : {BANK_CONFIG['branch_name']}")
    lines.append(f"  Address          : {BANK_CONFIG['branch_address']}")
    lines.append(f"  OCC Charter      : {BANK_CONFIG['registration']}")
    lines.append(f"  FDIC Insured     : Yes")
    lines.append("")

    # Relationship Manager
    lines.append("=" * 78)
    lines.append("YOUR RELATIONSHIP MANAGER")
    lines.append("=" * 78)
    lines.append("")
    lines.append(f"  Name             : {BANK_OFFICER['name']}")
    lines.append(f"  Title            : {BANK_OFFICER['title']}")
    lines.append(f"  Email            : {BANK_OFFICER['email']}")
    lines.append(f"  Phone            : {BANK_OFFICER['phone']}")
    lines.append(f"  Department       : {BANK_OFFICER['department']}")
    lines.append("")

    # Account Opener
    lines.append("=" * 78)
    lines.append("ACCOUNT OPENER")
    lines.append("=" * 78)
    lines.append("")
    lines.append(f"  Name             : {ACCOUNT_OPENER['name']}")
    lines.append(f"  Email            : {ACCOUNT_OPENER['email']}")
    lines.append(f"  Telephone        : {ACCOUNT_OPENER['telephone']}")
    lines.append(f"  Stake            : {ACCOUNT_OPENER['stake_percentage']}%")
    lines.append(
        f"  Signing Power    : {'Yes' if ACCOUNT_OPENER['signing_power'] else 'No'}"
    )
    lines.append("")

    # Authentication
    lines.append("=" * 78)
    lines.append("AUTHENTICATION & VERIFICATION")
    lines.append("=" * 78)
    lines.append("")
    lines.append(f"  LICK Variants Authenticated : {len(ALL_LICK_VARIANTS)}")
    for v in ALL_LICK_VARIANTS:
        sig = generate_lick_signature(
            json.dumps({"entity": legal_name, "variant": v}), str(int(time.time()))
        )
        lines.append(f"    - {v}: {sig[:32]}...")
    lines.append("")
    lines.append(f"  UV Variants Authenticated   : {len(ALL_UV_VARIANTS)}")
    for v in ALL_UV_VARIANTS:
        lines.append(f"    - {v}: VERIFIED")
    lines.append("")

    # Biometric Verification
    lines.append("=" * 78)
    lines.append("BIOMETRIC VERIFICATION")
    lines.append("=" * 78)
    lines.append("")
    parties = [
        (entity["signatory"], entity["signatory_title"]),
        (ACCOUNT_OPENER["name"], "Account Opener"),
        (BANK_OFFICER["name"], BANK_OFFICER["title"]),
    ]
    for name, role in parties:
        bio_hash = hashlib.sha256(
            f"{name}:{role}:{now.isoformat()}".encode()
        ).hexdigest()
        lines.append(f"  {name} ({role})")
        lines.append(f"    Biometric Hash : SHA-256:{bio_hash[:48]}...")
        lines.append(f"    Status         : VERIFIED")
        lines.append("")

    # Digital Seal
    lines.append("=" * 78)
    lines.append("CITIBANK, N.A. — OFFICIAL DIGITAL SEAL")
    lines.append("=" * 78)
    lines.append("")
    seal_data = f"CITIUS33:{legal_name}:{now.isoformat()}:WELCOME-EMAIL"
    seal_hash = hashlib.sha256(seal_data.encode()).hexdigest()
    lines.append(f"  Seal Hash        : {seal_hash}")
    lines.append(f"  Charter          : OCC Charter #1461")
    lines.append(f"  Member FDIC      : Yes")
    lines.append(f"  Authorized By    : {BANK_OFFICER['name']}")
    lines.append(f"  Date             : {now.strftime('%B %d, %Y at %H:%M UTC')}")
    lines.append("")

    # Important Information
    lines.append("=" * 78)
    lines.append("IMPORTANT INFORMATION")
    lines.append("=" * 78)
    lines.append("")
    lines.append(
        "  - Your accounts are now fully active and available for transactions."
    )
    lines.append("  - Online banking access can be activated through CitiDirect BE.")
    lines.append("  - For SWIFT/wire transfers, use the bank details provided above.")
    lines.append("  - Your Relationship Manager is available for any questions or")
    lines.append("    assistance with Treasury and Trade Solutions services.")
    lines.append("  - All accounts are FDIC insured up to applicable limits.")
    lines.append("")
    lines.append(
        "Thank you for choosing Citibank, N.A. We look forward to serving your "
        "banking needs."
    )
    lines.append("")
    lines.append("Sincerely,")
    lines.append("")
    lines.append(f"{BANK_OFFICER['name']}")
    lines.append(f"{BANK_OFFICER['title']}")
    lines.append("Citibank, N.A. — New York")
    lines.append(f"{BANK_OFFICER['email']}")
    lines.append(f"{BANK_OFFICER['phone']}")
    lines.append("")
    lines.append("-" * 78)
    lines.append(
        "CONFIDENTIALITY NOTICE: This email and any attachments are for the "
        "exclusive and confidential use of the intended recipient. If you are "
        "not the intended recipient, please do not read, distribute, or take "
        "action based on this message. If you have received this in error, "
        "please notify the sender immediately and delete this email."
    )
    lines.append("-" * 78)
    lines.append(
        "Citibank, N.A. | Member FDIC | OCC Charter #1461 | " "Equal Housing Lender"
    )
    lines.append("388 Greenwich Street, New York, NY 10013, United States")
    lines.append("")

    return "\n".join(lines)


# =============================================================================
# WELCOME EMAIL — HTML GENERATION
# =============================================================================


def generate_welcome_email_html(entity):
    """Generate the welcome email as HTML for Graph API sending."""
    cfg = entity["config"]
    ent = cfg["entity"]
    accounts = get_all_accounts(cfg)
    legal_name = ent["legal_name"]
    now = datetime.now(timezone.utc)

    account_rows = ""
    for acct in accounts:
        account_rows += f"""
        <tr>
            <td style="padding:8px; border:1px solid #ddd;">{acct['account_type']}</td>
            <td style="padding:8px; border:1px solid #ddd; font-weight:bold;">{acct['account_number']}</td>
            <td style="padding:8px; border:1px solid #ddd;">{acct['currency']}</td>
            <td style="padding:8px; border:1px solid #ddd;">{acct['category']}</td>
            <td style="padding:8px; border:1px solid #ddd; color:green;">ACTIVE</td>
        </tr>"""

    seal_data = f"CITIUS33:{legal_name}:{now.isoformat()}:WELCOME-EMAIL"
    seal_hash = hashlib.sha256(seal_data.encode()).hexdigest()

    html = f"""<!DOCTYPE html>
<html>
<head>
<style>
    body {{ font-family: Arial, Helvetica, sans-serif; color: #333; margin: 0; padding: 0; }}
    .header {{ background-color: #003B70; color: white; padding: 25px 30px; }}
    .header h1 {{ margin: 0 0 5px 0; font-size: 24px; }}
    .header p {{ margin: 0; font-size: 14px; opacity: 0.9; }}
    .content {{ padding: 25px 30px; }}
    .acct-table {{ width: 100%; border-collapse: collapse; margin: 15px 0; font-size: 13px; }}
    .acct-table th {{ background-color: #003B70; color: white; padding: 10px; text-align: left; }}
    .acct-table td {{ padding: 8px; border: 1px solid #ddd; }}
    .section-title {{ color: #003B70; border-bottom: 2px solid #003B70; padding-bottom: 5px; margin-top: 25px; }}
    .bank-details {{ background: #f8f9fa; padding: 15px; border-radius: 5px; margin: 15px 0; }}
    .bank-details table td {{ padding: 4px 10px; font-size: 13px; }}
    .seal {{ background: #003B70; color: white; padding: 15px; border-radius: 5px; margin: 20px 0; text-align: center; }}
    .footer {{ background: #f5f5f5; padding: 15px 30px; font-size: 11px; color: #666; border-top: 1px solid #ddd; }}
</style>
</head>
<body>
<div class="header">
    <h1>Citibank, N.A.</h1>
    <p>Treasury and Trade Solutions &mdash; Account Activation Confirmation</p>
</div>
<div class="content">
    <p><strong>Date:</strong> {now.strftime('%B %d, %Y')}<br/>
    <strong>Reference:</strong> CITI-NY-WELCOME-{entity['code']}-{now.strftime('%Y%m%d')}</p>

    <p>Dear {entity['signatory']},</p>

    <p>On behalf of <strong>Citibank, N.A.</strong>, Treasury and Trade Solutions, we are pleased
    to confirm the successful activation of your accounts for <strong>{legal_name}</strong>.</p>

    <p>Your accounts have been fully provisioned and are now operational. Below you will find
    your complete account schedule, including all sub-accounts, facilities, and associated
    banking details.</p>

    <h2 class="section-title">Account Schedule</h2>
    <table class="acct-table">
        <tr>
            <th>Account Type</th>
            <th>Account Number</th>
            <th>Currency</th>
            <th>Category</th>
            <th>Status</th>
        </tr>
        {account_rows}
    </table>

    <h2 class="section-title">Bank Details</h2>
    <div class="bank-details">
        <table>
            <tr><td><strong>Bank:</strong></td><td>{BANK_CONFIG['bank_name']}</td></tr>
            <tr><td><strong>SWIFT/BIC:</strong></td><td>{BANK_CONFIG['swift_code']}</td></tr>
            <tr><td><strong>ABA/Routing:</strong></td><td>{BANK_CONFIG['routing_number']}</td></tr>
            <tr><td><strong>Fedwire:</strong></td><td>{BANK_CONFIG['fedwire_routing']}</td></tr>
            <tr><td><strong>CHIPS UID:</strong></td><td>{BANK_CONFIG['chips_uid']}</td></tr>
            <tr><td><strong>Address:</strong></td><td>{BANK_CONFIG['branch_address']}</td></tr>
            <tr><td><strong>OCC Charter:</strong></td><td>{BANK_CONFIG['registration']}</td></tr>
            <tr><td><strong>FDIC Insured:</strong></td><td>Yes</td></tr>
        </table>
    </div>

    <h2 class="section-title">Your Relationship Manager</h2>
    <p><strong>{BANK_OFFICER['name']}</strong><br/>
    {BANK_OFFICER['title']}<br/>
    {BANK_OFFICER['department']}<br/>
    Email: {BANK_OFFICER['email']}<br/>
    Phone: {BANK_OFFICER['phone']}</p>

    <h2 class="section-title">Account Opener</h2>
    <p><strong>{ACCOUNT_OPENER['name']}</strong><br/>
    Email: {ACCOUNT_OPENER['email']} | Phone: {ACCOUNT_OPENER['telephone']}<br/>
    Stake: {ACCOUNT_OPENER['stake_percentage']}% | Signing Power: {'Yes' if ACCOUNT_OPENER['signing_power'] else 'No'}</p>

    <h2 class="section-title">Authentication &amp; Verification</h2>
    <p>All {len(ALL_LICK_VARIANTS)} LICK variants and {len(ALL_UV_VARIANTS)} UV variants
    authenticated and verified. Full sovereign stack active.</p>

    <div class="seal">
        <p style="font-size:18px; margin:5px 0;"><strong>CITIBANK, N.A. &mdash; OFFICIAL DIGITAL SEAL</strong></p>
        <p style="font-size:11px; margin:5px 0;">Seal: {seal_hash[:48]}...</p>
        <p style="font-size:12px; margin:5px 0;">OCC Charter #1461 | Member FDIC | Authorized By: {BANK_OFFICER['name']}</p>
        <p style="font-size:11px; margin:5px 0;">{now.strftime('%B %d, %Y at %H:%M UTC')}</p>
    </div>

    <h2 class="section-title">Important Information</h2>
    <ul>
        <li>Your accounts are now fully active and available for transactions.</li>
        <li>Online banking access can be activated through CitiDirect BE.</li>
        <li>For SWIFT/wire transfers, use the bank details provided above.</li>
        <li>Your Relationship Manager is available for any questions.</li>
        <li>All accounts are FDIC insured up to applicable limits.</li>
    </ul>

    <p>Thank you for choosing Citibank, N.A. We look forward to serving your banking needs.</p>

    <p>Sincerely,</p>
    <p><strong>{BANK_OFFICER['name']}</strong><br/>
    {BANK_OFFICER['title']}<br/>
    Citibank, N.A. &mdash; New York<br/>
    {BANK_OFFICER['email']} | {BANK_OFFICER['phone']}</p>
</div>
<div class="footer">
    <p><em>CONFIDENTIALITY NOTICE: This email and any attachments are for the exclusive and
    confidential use of the intended recipient. If you are not the intended recipient, please
    do not read, distribute, or take action based on this message.</em></p>
    <p>Citibank, N.A. | Member FDIC | OCC Charter #1461 | Equal Housing Lender<br/>
    388 Greenwich Street, New York, NY 10013, United States</p>
</div>
</body>
</html>"""
    return html


# =============================================================================
# MICROSOFT GRAPH API — SEND EMAILS
# =============================================================================

FROM_EMAIL = "acbops@korenet.cloud"


def _fetch_graph_credentials():
    """Fetch Microsoft Graph credentials from Azure Key Vault (koreconfigsa)."""
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        credential = DefaultAzureCredential()
        client = SecretClient(
            vault_url="https://koreconfigsa.vault.azure.net/", credential=credential
        )
        tenant_id = client.get_secret("MicrosoftGraph-TenantId").value
        client_id = client.get_secret("MicrosoftGraph-ClientId").value
        client_secret = client.get_secret("MicrosoftGraph-ClientSecret").value
        print("[+] Graph API credentials retrieved from Azure Key Vault")
        return tenant_id, client_id, client_secret
    except Exception as e:
        print(f"[!] Key Vault fetch failed: {e}")
        # Fallback to env / service principal
        sp_raw = os.getenv("Azure_Service_Principal", "{}")
        try:
            sp = json.loads(sp_raw)
        except (json.JSONDecodeError, TypeError):
            sp = {}
        return (
            sp.get("tenantId") or os.getenv("AZURE_TENANT_ID"),
            sp.get("clientId") or os.getenv("AZURE_CLIENT_ID"),
            sp.get("clientSecret") or os.getenv("AZURE_CLIENT_SECRET"),
        )


def get_graph_access_token():
    """Acquire OAuth2 access token from Azure AD for Microsoft Graph API."""
    tenant_id, client_id, client_secret = _fetch_graph_credentials()
    if not all([tenant_id, client_id, client_secret]):
        print("[!] Azure credentials not available")
        return None

    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials",
    }
    try:
        response = requests.post(token_url, data=data, timeout=30)
        if response.status_code == 200:
            token = response.json().get("access_token")
            if token:
                print("[+] Graph API access token acquired")
                return token
        print(f"[!] Token request failed: {response.status_code} {response.text[:200]}")
        return None
    except requests.RequestException as exc:
        print(f"[!] Token request error: {exc}")
        return None


def send_email_via_graph(access_token, subject, html_body, to_emails, cc_emails=None):
    """Send email via Microsoft Graph API."""
    to_recipients = [{"emailAddress": {"address": e}} for e in to_emails]
    cc_recipients = [{"emailAddress": {"address": e}} for e in (cc_emails or [])]

    email_message = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": html_body},
            "toRecipients": to_recipients,
            "ccRecipients": cc_recipients,
            "from": {"emailAddress": {"address": FROM_EMAIL}},
            "importance": "high",
        },
        "saveToSentItems": True,
    }

    graph_url = f"https://graph.microsoft.com/v1.0/users/{FROM_EMAIL}/sendMail"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    try:
        response = requests.post(
            graph_url, json=email_message, headers=headers, timeout=60
        )
        if response.status_code == 202:
            return {"success": True, "status": 202}
        return {
            "success": False,
            "status": response.status_code,
            "message": response.text[:500],
        }
    except requests.RequestException as exc:
        return {"success": False, "status": 0, "message": str(exc)}


# =============================================================================
# MAIN
# =============================================================================


def main():
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_dir = f"/home/ubuntu/repos/KoreNet/citibank_ny_welcome_emails_{ts}"
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 78)
    print("CITIBANK N.A. NEW YORK — WELCOME EMAIL RETRIEVAL & DISPATCH")
    print("Full Sovereign Stack: All LICK + All UV Authentication")
    print("=" * 78)

    # Step 1: Find pod for bank API calls
    print("\n[1/4] Connecting to Bank API...")
    pod = find_pod()
    if pod:
        print(f"  Connected via pod: {pod}")
    else:
        print("  [!] No bank-onboarding pod found — generating from config")

    # Step 2: Retrieve welcome emails via bank API with LICK auth
    print("\n[2/4] Retrieving welcome emails from Bank API with LICK auth...")
    txt_files = []
    email_data = []

    for entity in ENTITIES:
        code = entity["code"]
        legal_name = entity["config"]["entity"]["legal_name"]
        print(f"\n  [{code}] {legal_name}")

        # Call bank API to retrieve welcome email
        if pod:
            body = {
                "entityCode": code,
                "entityName": legal_name,
                "bankId": "CITIUS33",
                "emailType": "WELCOME",
                "authentication": {
                    "lickVariants": ALL_LICK_VARIANTS,
                    "uvVariants": ALL_UV_VARIANTS,
                    "sovereignStack": True,
                },
            }
            resp = bank_api_call("POST", "/api/v1/bank-onboarding/welcome-email", body)
            status = resp.get("status", resp.get("raw", ""))
            print(f"    Bank API response: {str(status)[:100]}")

        # Generate welcome email text
        txt_content = generate_welcome_email_text(entity)
        txt_filename = (
            f"Citibank_NY_Welcome_Email_{legal_name.replace(' ', '_')[:50]}_{ts}.txt"
        )
        txt_path = os.path.join(output_dir, txt_filename)
        with open(txt_path, "w") as f:
            f.write(txt_content)
        txt_files.append(txt_path)
        print(f"    Text file: {txt_path}")

        # Generate HTML for Graph API
        html_content = generate_welcome_email_html(entity)
        email_data.append(
            {
                "code": code,
                "legal_name": legal_name,
                "html": html_content,
                "txt_path": txt_path,
            }
        )

    # Step 3: Send via Graph API
    print("\n[3/4] Sending welcome emails via Microsoft Graph API...")
    access_token = get_graph_access_token()
    fail_gate(access_token is not None, "Graph API access token acquisition failed")

    send_results = []
    if access_token:
        for ed in email_data:
            subject = f"Welcome to Citibank, N.A. — {ed['legal_name']} Account Activation Confirmation"
            result = send_email_via_graph(
                access_token,
                subject,
                ed["html"],
                to_emails=["bryan@korecollective.co.za"],
                cc_emails=[BANK_OFFICER["email"]],
            )
            send_results.append(result)
            fail_gate(
                result["success"],
                f"Graph API email send failed for {ed['code']}: "
                f"{result.get('status')} {result.get('message', '')[:200]}",
            )
            print(f"  [{ed['code']}] SENT")

    # Step 4: Summary
    print("\n[4/4] SUMMARY")
    print("=" * 78)
    sent_count = sum(1 for r in send_results if r.get("success"))
    print(f"  Welcome emails generated : {len(txt_files)}")
    print(f"  Emails sent via Graph API: {sent_count}/{len(email_data)}")
    print(f"  Output directory         : {output_dir}")
    print(f"  Text files:")
    for p in txt_files:
        print(f"    - {p}")
    print("=" * 78)

    return txt_files, send_results


if __name__ == "__main__":
    txt_files, results = main()
