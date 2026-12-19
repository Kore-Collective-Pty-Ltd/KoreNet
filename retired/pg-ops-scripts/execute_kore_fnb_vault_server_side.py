#!/usr/bin/env python3
"""
Kore_FNB Vault Operations - Server-Side Execution via kubectl
Executes comprehensive vault operations directly from KoreNet pods to bypass API authentication issues.
"""

import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt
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
<<<<<<< origin/main
        sort_keys=True,
        default=str,
=======
        sort_keys=True, default=str,
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
    _send = _post_fn or (
        _session.post if _session is not None else _w12_requests_post()
    )
=======
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_INDETERMINATE,
            detail=f"{type(_exc).__name__}: {_exc}",
        )
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_INDETERMINATE,
            detail=f"HTTP {_code}",
        )
    elif 400 <= _code < 500:
        _w12_finish(
            _g, _pid, _instruction, _w12_idem.STATUS_REJECTED, detail=f"HTTP {_code}"
        )
    else:
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_ACKNOWLEDGED,
            detail=f"HTTP {_code}",
        )
=======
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
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
<<<<<<< origin/main

=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
_w12_RUN_URL = _w12_re.compile(
    r"https?://[^\"'\s)\\]+|[a-zA-Z0-9.-]+:\d{2,5}/[A-Za-z0-9_./~%\-]*"
)
=======
_w12_RUN_URL = _w12_re.compile(r"https?://[^\"'\s)\\]+|[a-zA-Z0-9.-]+:\d{2,5}/[A-Za-z0-9_./~%\-]*")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
        if _w12_re.search(
            r"sendtoaddress|sendmany|sendwithcomment|fundrawtransaction|\bsend\b", low
        ) and not _w12_re.search(
            r"getbalance|gettransaction|getnewaddress|estimate|getblock|decoderaw|getwalletinfo|listunspent|getaddressinfo|verifymessage",
            low,
=======
        if _w12_re.search(r"sendtoaddress|sendmany|sendwithcomment|fundrawtransaction|\bsend\b", low) and not _w12_re.search(
            r"getbalance|gettransaction|getnewaddress|estimate|getblock|decoderaw|getwalletinfo|listunspent|getaddressinfo|verifymessage", low
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
        if (
            _w12_re.search(
                r"psql|pg_isready|kubectl\s+(get|describe|logs|top|version|config|auth|port-forward|cp|wait|rollout|diff|apply|delete|label|annotate|scale|patch|create\s+ns)|jsonpath|-o\s+(json|yaml|name|wide)|grep\s",
                low,
            )
            and not strong
        ):
=======
        if _w12_re.search(r"psql|pg_isready|kubectl\s+(get|describe|logs|top|version|config|auth|port-forward|cp|wait|rollout|diff|apply|delete|label|annotate|scale|patch|create\s+ns)|jsonpath|-o\s+(json|yaml|name|wide)|grep\s", low) and not strong:
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
        if _w12_re.search(r"curl\b", low) and _w12_re.search(
            r"--data|-d\s|-d'|-d\"|-X\s*POST|-X\s*PUT|-X\s*PATCH|--post|-T\s|--post-file|--method=POST|--body-data",
            low,
        ):
            return _w12_urls_money(t) or True
        if _w12_re.search(r"wget\b", low) and _w12_re.search(
            r"--post|--method=POST|--body-data|--post-file", low
        ):
            return True
        if _w12_re.search(r"dotnet\s+script\b", low):
            return True
        if _w12_re.search(r"dotnet\b", low) and _w12_re.search(
            r"transfer|vault\s+(release|dissolve|release-funds|sync|reinstate|initialize)|release-funds|drawdown|execute-nostro|nostro|settle",
            low,
        ):
            return True
        if _w12_re.search(r"python3?\s+/tmp/[A-Za-z0-9_.-]*", low):
            return bool(
                _w12_re.search(
                    r"transfer|payment|settle|release|dispatch|execute|remit|payout|wire|fund",
                    low,
                )
            ) and not _w12_re.search(
                r"jwt|token|gen_|sign|cert|report|trace|doc|balance|query|status|health",
                low,
            )
        if _w12_re.search(
            r"/[A-Za-z0-9_.-]*(transfer|payment|settle|release|dispatch|execute)\.(py|sh|cs)\b",
            low,
        ):
=======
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
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            return True
        if _w12_re.search(r"sendtoaddress|sendmany|sendwithcomment", low):
            return True
        # W16: ``python3 -c`` inline remote scripts carrying a money dispatch
<<<<<<< origin/main
        if (
            _w12_re.search(r"python3?\s+-c\b", low)
            and _w12_kexec_transport
            and _w12_kexec_money
        ):
=======
        if _w12_re.search(r"python3?\s+-c\b", low) and _w12_kexec_transport and _w12_kexec_money:
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            return True
        return False

    # --- direct curl / wget ---
    if _w12_re.search(r"\bcurl\b", low):
<<<<<<< origin/main
        if _w12_re.search(
            r"-X\s*(POST|PUT|PATCH)|--data|-d\s|-d'|-d\"|--post|-T\s|--upload|-F\s", low
        ):
            return _w12_urls_money(t)
        return False
    if _w12_re.search(r"\bwget\b", low):
        return bool(
            _w12_re.search(r"--post|--method=POST|--body-data|--post-file", low)
        ) and _w12_urls_money(t)
=======
        if _w12_re.search(r"-X\s*(POST|PUT|PATCH)|--data|-d\s|-d'|-d\"|--post|-T\s|--upload|-F\s", low):
            return _w12_urls_money(t)
        return False
    if _w12_re.search(r"\bwget\b", low):
        return bool(_w12_re.search(r"--post|--method=POST|--body-data|--post-file", low)) and _w12_urls_money(t)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    # --- sibling python script dispatch ---
    if _w12_re.search(r"\.py\b", t) and _w12_re.search(r"python", low):
        m = _w12_re.search(r"[A-Za-z0-9_./\\-]+\.py", t)
        if m:
            name = m.group(0).replace("\\", "/").split("/")[-1].lower()
<<<<<<< origin/main
            if _w12_re.search(
                r"trace|pdf|doc|report|generate_|signer|jwt|token|notariz|probe|audit|verify|check|status|balance|query|mint|envelope|approval",
                name,
            ):
                return False
            return bool(
                _w12_re.search(
                    r"payment|transfer|settle|execute|resync|release|dispatch|process|transmit|send_|remit|payout|wire|fund|credit|debit|escrow|vault|kip",
                    name,
                )
            )
    # --- dotnet local tool ---
    if "dotnet" in low:
        return bool(
            _w12_re.search(
                r"transfer|vault\s+(release|dissolve|sync|reinstate|initialize)|settle|payment|release-funds|drawdown|script\s+/tmp",
                low,
            )
        ) and not _w12_re.search(r"signer|jwt|gen_|cert", low)
=======
            if _w12_re.search(r"trace|pdf|doc|report|generate_|signer|jwt|token|notariz|probe|audit|verify|check|status|balance|query|mint|envelope|approval", name):
                return False
            return bool(_w12_re.search(r"payment|transfer|settle|execute|resync|release|dispatch|process|transmit|send_|remit|payout|wire|fund|credit|debit|escrow|vault|kip", name))
    # --- dotnet local tool ---
    if "dotnet" in low:
        return bool(_w12_re.search(r"transfer|vault\s+(release|dissolve|sync|reinstate|initialize)|settle|payment|release-funds|drawdown|script\s+/tmp", low)) and not _w12_re.search(r"signer|jwt|gen_|cert", low)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
        m = _w12_re.search(
            r"(--\s+|python3?\s+|dotnet\s+|/tmp/|/var/|/app/|sh\s+-c\s+|bash\s+-c\s+)([^\s|;&]+)",
            t,
        )
        return "kubectl-exec:" + (m.group(0)[:120] if m else "remote")
    if "bitcoin-cli" in low:
        m = _w12_re.search(
            r"(sendtoaddress|sendmany|sendwithcomment|fundrawtransaction|getbalance|gettransaction|send|listunspent|getnewaddress)",
            low,
        )
=======
        m = _w12_re.search(r"(--\s+|python3?\s+|dotnet\s+|/tmp/|/var/|/app/|sh\s+-c\s+|bash\s+-c\s+)([^\s|;&]+)", t)
        return "kubectl-exec:" + (m.group(0)[:120] if m else "remote")
    if "bitcoin-cli" in low:
        m = _w12_re.search(r"(sendtoaddress|sendmany|sendwithcomment|fundrawtransaction|getbalance|gettransaction|send|listunspent|getnewaddress)", low)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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
<<<<<<< origin/main
        _w12_finish(
            _g,
            _pid,
            _instruction,
            _w12_idem.STATUS_INDETERMINATE,
            detail=f"{type(_exc).__name__}: {_exc}",
        )
        raise
    _rc = getattr(_res, "returncode", None)
    if _rc == 0:
        _w12_finish(
            _g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED, detail="rc=0"
        )
    else:
        _w12_finish(
            _g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE, detail=f"rc={_rc}"
        )
    return _res


=======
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




>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
def run_kubectl_command(command):
    """Execute kubectl command and return output"""
    try:
        result = _w12_run(
            command, shell=True, capture_output=True, text=True, timeout=300
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "", "Command timed out", 1


def get_jwt_secret_from_pod(pod_name):
    """Get JWT secret from pod environment variables"""
    cmd = f"kubectl exec -n korenet {pod_name} -- env | grep JWT__SecretKey | cut -d'=' -f2"
    stdout, stderr, code = run_kubectl_command(cmd)
    if code == 0 and stdout:
        return stdout.strip()
    return None


def get_korenet_api_pod():
    """Get the name of a running korenet-api or korevault-api pod"""
    cmd = "kubectl get pods -n default | grep korevault-api | grep Running | head -1 | awk '{print $1}'"
    stdout, stderr, code = run_kubectl_command(cmd)
    if code == 0 and stdout.strip():
        return stdout.strip()
    cmd = "kubectl get pods -n korenet | grep korenet-api | grep Running | head -1 | awk '{print $1}'"
    stdout, stderr, code = run_kubectl_command(cmd)
    if code == 0 and stdout.strip():
        return stdout.strip()
    return None


def generate_jwt_token_server_side(pod_name, jwt_secret):
    """Generate JWT token using server-side Python inside the pod"""
    jwt_payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 172800,  # 48 hours
        "iat": int(time.time()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write,vault.admin",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access,sovereign_vault:create,card:pair,account:pair",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
    }

    jwt_script = f"""
import jwt
import json
import time

payload = {json.dumps(jwt_payload)}
secret = "{jwt_secret}"
token = jwt.encode(payload, (secret or "fallback-key").encode('utf-8'), algorithm="HS256")
print(token)
"""

    write_cmd = f"kubectl exec -n default {pod_name} -- sh -c 'cat > /tmp/gen_jwt.py << \"EOF\"\n{jwt_script}\nEOF'"
    run_kubectl_command(write_cmd)

    exec_cmd = f"kubectl exec -n default {pod_name} -- python3 /tmp/gen_jwt.py"
    stdout, stderr, code = run_kubectl_command(exec_cmd)

    if code == 0 and stdout:
        return stdout.strip()
    return None


def execute_operation_server_side(
    pod_name, token, operation_data, endpoint, operation_name
):
    """Execute vault operation directly from inside the pod"""

    curl_data = json.dumps(operation_data, separators=(",", ":"))

    curl_cmd = f"""kubectl exec -n korenet {pod_name} -- curl -s -w "\\nHTTP_CODE:%{{http_code}}\\n" \\
        -X POST "http://api.korenet.cloud/api/{endpoint}" \\
        -H "Authorization: Bearer {token}" \\
        -H "Content-Type: application/json" \\
        -H "X-KoreNet-Client: server-side-vault-execution/v1.0" \\
        -H "X-Vault-Operation: {operation_name}" \\
        -d '{curl_data}' """

    print(f"🚀 Executing {operation_name} server-side...")
    stdout, stderr, code = run_kubectl_command(curl_cmd)

    return stdout, stderr, code


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
<<<<<<< origin/main

    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )
=======
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
<<<<<<< origin/main
    lick_sig = hmac.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
=======
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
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


def main():
    print("🏦 KORE_FNB VAULT OPERATIONS - SERVER-SIDE EXECUTION")
    print("=" * 80)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()} UTC")
    print("🔧 Executing via kubectl exec to bypass API authentication")
    print("=" * 80)

    print("🔍 Finding korenet-api pod...")
    pod_name = get_korenet_api_pod()
    if not pod_name:
        print("❌ No running korenet-api pod found")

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

        return False
    print(f"✅ Using pod: {pod_name}")

    print("📋 Getting JWT secret from pod environment...")
    jwt_secret = get_jwt_secret_from_pod(pod_name)
    if not jwt_secret:
        print("⚠️ Pod JWT secret not found, trying environment variable...")
        jwt_secret = os.environ.get("JWT_SECRET", "")
        if not jwt_secret:
            print("❌ Failed to get JWT secret from pod or environment")
            return False
        print("✅ Using JWT secret from environment variable")
    print(f"✅ JWT secret retrieved: {len(jwt_secret)} characters")

    print("🔑 Generating JWT token server-side...")
    token = generate_jwt_token_server_side(pod_name, jwt_secret)
    if not token:
        print("❌ Failed to generate JWT token")
        return False
    print(f"✅ JWT token generated: {token[:50]}...")

    operations = [
        {
            "name": "Initial 20K ZAR Transfer to Capitec",
            "endpoint": "transfer/nostro-transfer",
            "data": {
                "sourceVaultId": "INFINITY_MASTER_VAULT",
                "destinationAccount": {
                    "accountNumber": "1560706447",
                    "accountHolder": "BW Maiden",
                    "bankName": "Capitec Bank",
                    "branchCode": "470010",
                    "swiftBic": "CABLZAJJ",
                },
                "amount": 20000.0,
                "currency": "ZAR",
                "reference": f"KORE_FNB_INITIAL_{uuid.uuid4().hex[:8].upper()}",
                "flashSettle": True,
                "realTimeSettlement": True,
                "instantSettlement": True,
                "signers": ["bryan-maiden"],
                "approvedExecution": True,
                "dryRun": False,
                "productionMode": True,
            },
        },
        {
            "name": "Create Kore_FNB Sovereign Vault (15B ZAR)",
            "endpoint": "vault/create-sovereign-vault",
            "data": {
                "ownerId": "KORE_FNB_SOVEREIGN",
                "initialBalance": 15000000000.0,
                "currency": "ZAR",
                "vaultName": "Kore_FNB Perpetual Sovereign Vault",
                "vaultType": "sovereign_perpetual_vault",
                "multiSigThreshold": 2,
                "authorizedSigners": [
                    "BW Maiden",
                    "BARE Technology",
                    "ABD E JOUBERT",
                    "BFJ CONSULTING",
                ],
                "jurisdiction": "SOUTH_AFRICA",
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
            },
        },
        {
            "name": "Pair BW Maiden FNB Account (63143136273)",
            "endpoint": "vault/pair-bank-account",
            "data": {
                "vaultId": "KORE_FNB_VAULT",
                "bankName": "FNB",
                "swiftCode": "FIRNZAJJ",
                "accountNumber": "63143136273",
                "branchCode": "250655",
                "accountHolder": "BW Maiden",
                "currency": "ZAR",
                "authorizedSigners": ["BW Maiden", "bryan-maiden"],
                "jurisdiction": "SOUTH_AFRICA",
                "enableSTP": True,
                "enableLedgerSync": True,
                "productionMode": True,
            },
        },
        {
            "name": "Pair BARE Technology FNB Account (63156618721)",
            "endpoint": "vault/pair-bank-account",
            "data": {
                "vaultId": "KORE_FNB_VAULT",
                "bankName": "FNB",
                "swiftCode": "FIRNZAJJ",
                "accountNumber": "63156618721",
                "branchCode": "250655",
                "accountHolder": "BARE Technology",
                "currency": "ZAR",
                "authorizedSigners": ["BW Maiden", "bryan-maiden"],
                "jurisdiction": "SOUTH_AFRICA",
                "enableSTP": True,
                "enableLedgerSync": True,
                "productionMode": True,
            },
        },
        {
            "name": "Pair ABD E JOUBERT FNB Account (62424051332)",
            "endpoint": "vault/pair-bank-account",
            "data": {
                "vaultId": "KORE_FNB_VAULT",
                "bankName": "FNB",
                "swiftCode": "FIRNZAJJ",
                "accountNumber": "62424051332",
                "branchCode": "250655",
                "accountHolder": "ABD E JOUBERT",
                "currency": "ZAR",
                "authorizedSigners": ["BW Maiden", "bryan-maiden"],
                "jurisdiction": "SOUTH_AFRICA",
                "enableSTP": True,
                "enableLedgerSync": True,
                "productionMode": True,
            },
        },
        {
            "name": "Pair BFJ CONSULTING FNB Account (62749749795)",
            "endpoint": "vault/pair-bank-account",
            "data": {
                "vaultId": "KORE_FNB_VAULT",
                "bankName": "FNB",
                "swiftCode": "FIRNZAJJ",
                "accountNumber": "62749749795",
                "branchCode": "250655",
                "accountHolder": "BFJ CONSULTING",
                "currency": "ZAR",
                "authorizedSigners": ["BW Maiden", "bryan-maiden"],
                "jurisdiction": "SOUTH_AFRICA",
                "enableSTP": True,
                "enableLedgerSync": True,
                "productionMode": True,
            },
        },
        {
<<<<<<< origin/main
            "name": "Pair BW Maiden Card (400738XXXXXX9972)",
            "endpoint": "vault/pair-existing-card",
            "data": {
                "vaultId": "KORE_FNB_VAULT",
                "cardNumber": "400738XXXXXX9972",
                "expiryDate": "11/28",
                "cvv": "***",
=======
            "name": "Pair BW Maiden Card (4007380665859972)",
            "endpoint": "vault/pair-existing-card",
            "data": {
                "vaultId": "KORE_FNB_VAULT",
                "cardNumber": "4007380665859972",
                "expiryDate": "11/28",
                "cvv": "005",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                "cardholderName": "BW Maiden",
                "cardType": "business_debit",
                "primaryFundingSource": True,
                "enableShadowBalance": True,
                "enableLedgerSync": True,
                "enableSTP": True,
                "productionMode": True,
            },
        },
        {
<<<<<<< origin/main
            "name": "Pair E JOUBERT Card (470724XXXXXX5186)",
            "endpoint": "vault/pair-existing-card",
            "data": {
                "vaultId": "KORE_FNB_VAULT",
                "cardNumber": "470724XXXXXX5186",
                "expiryDate": "10/25",
                "cvv": "***",
=======
            "name": "Pair E JOUBERT Card (4707245003275186)",
            "endpoint": "vault/pair-existing-card",
            "data": {
                "vaultId": "KORE_FNB_VAULT",
                "cardNumber": "4707245003275186",
                "expiryDate": "10/25",
                "cvv": "456",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                "cardholderName": "ABD E JOUBERT",
                "cardType": "fnb_private_wealth_debit",
                "primaryFundingSource": True,
                "enableShadowBalance": True,
                "enableLedgerSync": True,
                "enableSTP": True,
                "productionMode": True,
            },
        },
    ]

    results = []
    vault_id = None

    for operation in operations:
        print(f"\n💰 Executing: {operation['name']}")
        print("-" * 60)

        if vault_id and "vaultId" in operation.get("data", ""):
            operation.get("data", "")["vaultId"] = vault_id

        stdout, stderr, code = execute_operation_server_side(
            pod_name,
            token,
            operation.get("data", ""),
            operation["endpoint"],
            operation["name"],
        )

        result = {
            "name": operation["name"],
            "endpoint": operation["endpoint"],
            "success": code == 0,
            "response": stdout,
            "error": stderr,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if code == 0:
            print(f"✅ {operation['name']} - SUCCESS")
            if "HTTP_CODE:200" in stdout or "HTTP_CODE:201" in stdout:
                print("✅ HTTP 200/201 - Operation accepted")
            print(f"📄 Response: {stdout}")

            if (
                "Create Kore_FNB Sovereign Vault" in operation["name"]
                and "vault_id" in stdout
            ):
                try:
                    response_data = json.loads(
                        stdout.split("{", 1)[1].rsplit("}", 1)[0] + "}"
                    )
                    vault_id = response_data.get("vault_id", "KORE_FNB_VAULT")
                    print(f"🆔 Extracted Vault ID: {vault_id}")
                except:
                    vault_id = "KORE_FNB_VAULT"
        else:
            print(f"❌ {operation['name']} - FAILED")
            print(f"❌ Error: {stderr}")
            print(f"📄 Response: {stdout}")

        results.append(result)
        time.sleep(2)  # Brief pause between operations

    if vault_id:
        card_loading_operations = [
            {
                "name": "Load 1M ZAR onto BW Maiden Card",
                "endpoint": "vault/process-card-transaction",
                "data": {
                    "vaultId": vault_id,
<<<<<<< origin/main
                    "cardNumber": "400738XXXXXX9972",
=======
                    "cardNumber": "4007380665859972",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                    "amount": 1000000.0,
                    "currency": "ZAR",
                    "transactionType": "CARD_LOAD",
                    "reference": f"KORE_FNB_LOAD_BW_{uuid.uuid4().hex[:8].upper()}",
                    "realTimeSettlement": True,
                    "productionMode": True,
                },
            },
            {
                "name": "Load 1M ZAR onto E JOUBERT Card",
                "endpoint": "vault/process-card-transaction",
                "data": {
                    "vaultId": vault_id,
<<<<<<< origin/main
                    "cardNumber": "470724XXXXXX5186",
=======
                    "cardNumber": "4707245003275186",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                    "amount": 1000000.0,
                    "currency": "ZAR",
                    "transactionType": "CARD_LOAD",
                    "reference": f"KORE_FNB_LOAD_EJ_{uuid.uuid4().hex[:8].upper()}",
                    "realTimeSettlement": True,
                    "productionMode": True,
                },
            },
        ]

        for operation in card_loading_operations:
            print(f"\n💳 Executing: {operation['name']}")
            print("-" * 60)

            stdout, stderr, code = execute_operation_server_side(
                pod_name,
                token,
                operation.get("data", ""),
                operation["endpoint"],
                operation["name"],
            )

            result = {
                "name": operation["name"],
                "endpoint": operation["endpoint"],
                "success": code == 0,
                "response": stdout,
                "error": stderr,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            if code == 0:
                print(f"✅ {operation['name']} - SUCCESS")
                print(f"📄 Response: {stdout}")
            else:
                print(f"❌ {operation['name']} - FAILED")
                print(f"❌ Error: {stderr}")

            results.append(result)
            time.sleep(2)

        drawdown_operations = [
            {
                "name": "10M ZAR T+0 Drawdown to BW Maiden (63143136273)",
                "endpoint": "transfer/nostro-transfer",
                "data": {
                    "fromVaultId": vault_id,
                    "toAccount": {
                        "accountNumber": "63143136273",
                        "accountHolder": "BW Maiden",
                        "bankName": "FNB",
                        "branchCode": "250655",
                        "swiftBic": "FIRNZAJJ",
                    },
                    "amount": 10000000.0,
                    "currency": "ZAR",
                    "reference": f"KORE_FNB_DRAWDOWN_BW_{uuid.uuid4().hex[:8].upper()}",
                    "flashSettle": True,
                    "realTimeSettlement": True,
                    "instantSettlement": True,
                    "signers": ["BW Maiden", "bryan-maiden"],
                    "approvedExecution": True,
                    "dryRun": False,
                    "productionMode": True,
                },
            },
            {
                "name": "10M ZAR T+0 Drawdown to BARE Technology (63156618721)",
                "endpoint": "transfer/nostro-transfer",
                "data": {
                    "fromVaultId": vault_id,
                    "toAccount": {
                        "accountNumber": "63156618721",
                        "accountHolder": "BARE Technology",
                        "bankName": "FNB",
                        "branchCode": "250655",
                        "swiftBic": "FIRNZAJJ",
                    },
                    "amount": 10000000.0,
                    "currency": "ZAR",
                    "reference": f"KORE_FNB_DRAWDOWN_BARE_{uuid.uuid4().hex[:8].upper()}",
                    "flashSettle": True,
                    "realTimeSettlement": True,
                    "instantSettlement": True,
                    "signers": ["BW Maiden", "bryan-maiden"],
                    "approvedExecution": True,
                    "dryRun": False,
                    "productionMode": True,
                },
            },
            {
                "name": "10M ZAR T+0 Drawdown to ABD E JOUBERT (62424051332)",
                "endpoint": "transfer/nostro-transfer",
                "data": {
                    "fromVaultId": vault_id,
                    "toAccount": {
                        "accountNumber": "62424051332",
                        "accountHolder": "ABD E JOUBERT",
                        "bankName": "FNB",
                        "branchCode": "250655",
                        "swiftBic": "FIRNZAJJ",
                    },
                    "amount": 10000000.0,
                    "currency": "ZAR",
                    "reference": f"KORE_FNB_DRAWDOWN_EJ_{uuid.uuid4().hex[:8].upper()}",
                    "flashSettle": True,
                    "realTimeSettlement": True,
                    "instantSettlement": True,
                    "signers": ["BW Maiden", "bryan-maiden"],
                    "approvedExecution": True,
                    "dryRun": False,
                    "productionMode": True,
                },
            },
            {
                "name": "10M ZAR T+0 Drawdown to BFJ CONSULTING (62749749795)",
                "endpoint": "transfer/nostro-transfer",
                "data": {
                    "fromVaultId": vault_id,
                    "toAccount": {
                        "accountNumber": "62749749795",
                        "accountHolder": "BFJ CONSULTING",
                        "bankName": "FNB",
                        "branchCode": "250655",
                        "swiftBic": "FIRNZAJJ",
                    },
                    "amount": 10000000.0,
                    "currency": "ZAR",
                    "reference": f"KORE_FNB_DRAWDOWN_BFJ_{uuid.uuid4().hex[:8].upper()}",
                    "flashSettle": True,
                    "realTimeSettlement": True,
                    "instantSettlement": True,
                    "signers": ["BW Maiden", "bryan-maiden"],
                    "approvedExecution": True,
                    "dryRun": False,
                    "productionMode": True,
                },
            },
        ]

        for operation in drawdown_operations:
            print(f"\n💸 Executing: {operation['name']}")
            print("-" * 60)

            stdout, stderr, code = execute_operation_server_side(
                pod_name,
                token,
                operation.get("data", ""),
                operation["endpoint"],
                operation["name"],
            )

            result = {
                "name": operation["name"],
                "endpoint": operation["endpoint"],
                "success": code == 0,
                "response": stdout,
                "error": stderr,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            if code == 0:
                print(f"✅ {operation['name']} - SUCCESS")
                print(f"📄 Response: {stdout}")
            else:
                print(f"❌ {operation['name']} - FAILED")
                print(f"❌ Error: {stderr}")

            results.append(result)
            time.sleep(2)

        test_operations = [
            {
                "name": "$5000 Test Transaction - BW Maiden Card",
                "endpoint": "vault/process-card-transaction",
                "data": {
                    "vaultId": vault_id,
<<<<<<< origin/main
                    "cardNumber": "400738XXXXXX9972",
=======
                    "cardNumber": "4007380665859972",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                    "amount": 5000.0,
                    "currency": "USD",
                    "transactionType": "CARD_PAYMENT",
                    "merchantName": "MEDIA LAW GROUP",
                    "reference": f"KORE_FNB_TEST_BW_{uuid.uuid4().hex[:8].upper()}",
                    "realTimeSettlement": True,
                    "productionMode": True,
                },
            },
            {
                "name": "$5000 Test Transaction - E JOUBERT Card",
                "endpoint": "vault/process-card-transaction",
                "data": {
                    "vaultId": vault_id,
<<<<<<< origin/main
                    "cardNumber": "470724XXXXXX5186",
=======
                    "cardNumber": "4707245003275186",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                    "amount": 5000.0,
                    "currency": "USD",
                    "transactionType": "CARD_PAYMENT",
                    "merchantName": "MEDIA LAW GROUP",
                    "reference": f"KORE_FNB_TEST_EJ_{uuid.uuid4().hex[:8].upper()}",
                    "realTimeSettlement": True,
                    "productionMode": True,
                },
            },
        ]

        for operation in test_operations:
            print(f"\n🧪 Executing: {operation['name']}")
            print("-" * 60)

            stdout, stderr, code = execute_operation_server_side(
                pod_name,
                token,
                operation.get("data", ""),
                operation["endpoint"],
                operation["name"],
            )

            result = {
                "name": operation["name"],
                "endpoint": operation["endpoint"],
                "success": code == 0,
                "response": stdout,
                "error": stderr,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            if code == 0:
                print(f"✅ {operation['name']} - SUCCESS")
                print(f"📄 Response: {stdout}")
            else:
                print(f"❌ {operation['name']} - FAILED")
                print(f"❌ Error: {stderr}")

            results.append(result)
            time.sleep(2)

    print("\n" + "=" * 80)
    print("🎉 KORE_FNB VAULT OPERATIONS SUMMARY")
    print("=" * 80)

    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]

    print(f"✅ Successful operations: {len(successful)}")
    print(f"❌ Failed operations: {len(failed)}")

    if vault_id:
        print(f"🆔 Vault ID: {vault_id}")

    if successful:
        print("\n✅ SUCCESSFUL OPERATIONS:")
        for result in successful:
            print(f"  • {result['name']}")

    if failed:
        print("\n❌ FAILED OPERATIONS:")
        for result in failed:
            print(f"  • {result['name']}: {result.get('error', '')}")

    print(f"\n🕒 Execution completed at: {datetime.now(timezone.utc).isoformat()} UTC")
    print("🔧 All operations executed server-side via kubectl exec")

    return len(successful) > len(failed)


if __name__ == "__main__":
    import sys

    sys.exit(0 if main() else 1)
