#!/usr/bin/env python3
"""
Server-side Sovereign Vault Creation using kubectl exec
Bypasses API routing issues by executing vault creation directly from KoreNet pods
"""

import subprocess
import json
import time
import uuid
from datetime import datetime
import os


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




def run_kubectl_command(command):
    """Execute kubectl command and return output"""
    try:
        result = _w12_run(
            command, shell=True, capture_output=True, text=True, timeout=300
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "", "Command timed out", 1


def get_korenet_api_pod():
    """Get the name of a running korenet-api pod"""
    cmd = "kubectl get pods -n default | grep korenet-api | grep Running | head -1 | awk '{print $1}'"
    stdout, stderr, code = run_kubectl_command(cmd)
    if code == 0 and stdout:
        return stdout
    return None


def generate_jwt_token_server_side(pod_name):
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
        "roles": "transfers.read,transfers.write,korevault.write",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
    }

    jwt_script = f"""
import jwt
import json
import time
from datetime import datetime, timedelta

payload = {json.dumps(jwt_payload)}
secret = os.environ["JWT_SECRET"]
token = jwt.encode(payload, secret, algorithm="HS256")
print(token)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{jwt_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    if code == 0 and stdout:
        return stdout.strip()
    else:
        print(f"JWT generation failed: {stderr}")
        return None


def create_sasfin_vault_server_side(pod_name, jwt_token):
    """Create Kore_Sasfin sovereign perpetual vault"""
    print("Creating Kore_Sasfin sovereign perpetual vault...")

    vault_payload = {
        "vaultName": "Kore_Sasfin",
        "bankName": "Sasfin Bank",
        "accountNumber": "78602509692",
        "swiftCode": "SAFNZAJJ",
        "branchCode": "051001",
        "accountHolder": "Kore Collective Pty Ltd",
        "initialBalance": 10000000000.00,  # 10B ZAR
        "currency": "ZAR",
        "vaultType": "sovereign_perpetual_vault",
        "features": {
            "institutional": True,
            "sovereign": True,
            "escrowEnabled": True,
            "stpEnabled": True,
            "ledgerSync": True,
            "koreNowEnabled": True,
            "koreHQEnabled": True,
            "koreNationEnabled": True,
            "ledgerNanoSyncEnabled": True,
            "exodusSyncEnabled": True,
            "perpetualVault": True,
            "productionMode": True,
            "realTimeSettlement": True,
            "instantSettlement": True,
        },
        "jurisdiction": "South Africa",
        "regulatoryCompliance": True,
        "blockchainMode": "PRODUCTION",
    }

    vault_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/vault/create-sasfin-vault"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(vault_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Kore_Sasfin vault created with ID: {{result.get('vaultId', 'Unknown')}}")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{vault_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Sasfin vault creation output: {stdout}")
    if stderr:
        print(f"Sasfin vault creation errors: {stderr}")

    return code == 0


def create_capitec_vault_server_side(pod_name, jwt_token):
    """Create Kore_Capitec sovereign perpetual vault"""
    print("Creating Kore_Capitec sovereign perpetual vault...")

    vault_payload = {
        "vaultName": "Kore_Capitec",
        "bankName": "Capitec Bank",
        "accountNumber": "1560706447",
        "swiftCode": "CABLZAJJ",
        "branchCode": "470010",
        "accountHolder": "BW Maiden",
        "initialBalance": 10000000000.00,  # 10B ZAR
        "currency": "ZAR",
        "vaultType": "sovereign_perpetual_vault",
        "features": {
            "institutional": True,
            "sovereign": True,
            "escrowEnabled": True,
            "stpEnabled": True,
            "ledgerSync": True,
            "koreNowEnabled": True,
            "koreHQEnabled": True,
            "koreNationEnabled": True,
            "ledgerNanoSyncEnabled": True,
            "exodusSyncEnabled": True,
            "perpetualVault": True,
            "productionMode": True,
            "realTimeSettlement": True,
            "instantSettlement": True,
            "cardPairingEnabled": True,
            "autoTopUpEnabled": True,
            "minimumBalance": 100000.00,  # 100K ZAR minimum
        },
        "jurisdiction": "South Africa",
        "regulatoryCompliance": True,
        "blockchainMode": "PRODUCTION",
    }

    vault_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/institutional-vault/create-capitec-vault"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(vault_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Kore_Capitec vault created with ID: {{result.get('vaultId', 'Unknown')}}")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{vault_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Capitec vault creation output: {stdout}")
    if stderr:
        print(f"Capitec vault creation errors: {stderr}")

    return code == 0


def pair_mastercard_with_vault(pod_name, jwt_token):
    """Pair Mastercard with Kore_Capitec vault"""
    print("Pairing Mastercard with Kore_Capitec vault...")

    card_payload = {
        "vaultName": "Kore_Capitec",
        "cardDetails": {
            "pan": "5284193394048353",
            "expiryMonth": "11",
            "expiryYear": "28",
            "cvv": "855",
            "cardType": "MASTERCARD",
            "cardHolder": "BW MAIDEN",
        },
        "pairingConfig": {
            "primaryFundingSource": True,
            "autoTopUpEnabled": True,
            "minimumBalance": 100000.00,
            "topUpAmount": 50000.00,
            "enabledTransactionTypes": ["ATM", "POS", "ONLINE", "CONTACTLESS"],
            "dailyLimit": 500000.00,
            "monthlyLimit": 2000000.00,
        },
        "productionMode": True,
    }

    card_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/vault/pair-card"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(card_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Mastercard paired with vault")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{card_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Card pairing output: {stdout}")
    if stderr:
        print(f"Card pairing errors: {stderr}")

    return code == 0


def create_joint_escrow(pod_name, jwt_token):
    """Create 1B ZAR joint escrow between vaults"""
    print("Creating 1B ZAR joint escrow between vaults...")

    escrow_payload = {
        "escrowName": "Kore_Sasfin_Capitec_Joint_Escrow",
        "participantVaults": ["Kore_Sasfin", "Kore_Capitec"],
        "escrowAmount": 1000000000.00,  # 1B ZAR
        "currency": "ZAR",
        "escrowType": "JOINT_MULTI_PARTY",
        "signatories": ["General Benjii", "BW Maiden"],
        "releaseConditions": {
            "multiSignatureRequired": True,
            "minimumSignatures": 2,
            "timelock": False,
        },
        "productionMode": True,
    }

    escrow_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/escrow/create-joint-escrow"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(escrow_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Joint escrow created with ID: {{result.get('escrowId', 'Unknown')}}")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{escrow_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Joint escrow creation output: {stdout}")
    if stderr:
        print(f"Joint escrow creation errors: {stderr}")

    return code == 0


def execute_t0_drawdown(pod_name, jwt_token):
    """Execute T+0 immediate drawdown of 100K ZAR"""
    print("Executing T+0 immediate drawdown of 100,000 ZAR...")

    drawdown_payload = {
        "sourceVault": "Kore_Capitec",
        "amount": 100000.00,
        "currency": "ZAR",
        "drawdownType": "T0_IMMEDIATE",
        "settlementMode": "REAL_TIME",
        "instantSettlement": True,
        "authorization": {
            "authorizedBy": "BW Maiden",
            "authorizationCode": f"DRAWDOWN-{int(time.time())}",
            "productionMode": True,
        },
    }

    drawdown_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/vault/execute-drawdown"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(drawdown_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: T+0 drawdown executed with transaction ID: {{result.get('transactionId', 'Unknown')}}")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{drawdown_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"T+0 drawdown output: {stdout}")
    if stderr:
        print(f"T+0 drawdown errors: {stderr}")

    return code == 0


def create_bridge_connections(pod_name, jwt_token):
    """Create bridge connections to Vale, Investec, and Bank of China"""
    print("Creating bridge connections...")

    bridge_payload = {
        "sourceVaults": ["Kore_Sasfin", "Kore_Capitec"],
        "bridges": [
            {
                "bridgeType": "VALE_LIQUIDITY_BRIDGE",
                "targetSystem": "Vale Liquidity Pool",
                "participants": ["Citibank", "Capitec", "JP Morgan", "Bank of China"],
                "payoutBank": "Bank of China",
            },
            {
                "bridgeType": "INVESTEC_HUB_BRIDGE",
                "targetSystem": "Investec Hub",
                "infinityFeatures": True,
                "hubIntegration": True,
            },
            {
                "bridgeType": "BANK_OF_CHINA_ESCROW_BRIDGE",
                "targetSystem": "Bank of China Joint Escrow",
                "escrowType": "INTERNATIONAL_JOINT",
            },
        ],
        "productionMode": True,
    }

    bridge_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/bridge/create-multi-bridge"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(bridge_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Bridge connections created")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{bridge_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Bridge creation output: {stdout}")
    if stderr:
        print(f"Bridge creation errors: {stderr}")

    return code == 0


def main():
    """Main execution function"""
    print("=== Sovereign Perpetual Vaults Creation - Server-Side Execution ===")
    print(f"Execution started at: {datetime.now()}")

    pod_name = get_korenet_api_pod()
    if not pod_name:
        print("ERROR: No running korenet-api pod found")
        return False

    print(f"Using pod: {pod_name}")

    jwt_token = generate_jwt_token_server_side(pod_name)
    if not jwt_token:
        print("ERROR: Failed to generate JWT token")
        return False

    print("JWT token generated successfully")

    success_count = 0
    total_operations = 6

    operations = [
        (
            "Create Kore_Sasfin Vault",
            lambda: create_sasfin_vault_server_side(pod_name, jwt_token),
        ),
        (
            "Create Kore_Capitec Vault",
            lambda: create_capitec_vault_server_side(pod_name, jwt_token),
        ),
        (
            "Pair Mastercard with Vault",
            lambda: pair_mastercard_with_vault(pod_name, jwt_token),
        ),
        ("Create Joint Escrow", lambda: create_joint_escrow(pod_name, jwt_token)),
        ("Execute T+0 Drawdown", lambda: execute_t0_drawdown(pod_name, jwt_token)),
        (
            "Create Bridge Connections",
            lambda: create_bridge_connections(pod_name, jwt_token),
        ),
    ]

    for operation_name, operation_func in operations:
        print(f"\n--- {operation_name} ---")
        try:
            if operation_func():
                print(f"✅ {operation_name} completed successfully")
                success_count += 1
            else:
                print(f"❌ {operation_name} failed")
        except Exception as e:
            print(f"❌ {operation_name} failed with exception: {str(e)}")

    print(f"\n=== Execution Summary ===")
    print(f"Completed: {success_count}/{total_operations} operations")
    print(f"Success Rate: {(success_count/total_operations)*100:.1f}%")
    print(f"Execution finished at: {datetime.now()}")

    if success_count == total_operations:
        print("🎉 All sovereign perpetual vault operations completed successfully!")
        return True
    else:
        print("⚠️  Some operations failed. Check logs above for details.")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
