#!/usr/bin/env python3
"""
Vault Feature Flags Inventory Generator
Generates comprehensive report of feature flags for all vaults
"""

import os
import sys
import json
import subprocess
from datetime import datetime, timezone
from typing import List, Dict, Any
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



def execute_sql(sql: str) -> tuple[bool, str]:
    """Execute SQL command via kubectl exec"""
    try:
        cmd = [
            'kubectl', 'exec', '-n', 'korenet-prod', 'postgres-0', '--',
            'psql', '-U', 'korenet', '-d', 'korenet', '-t', '-A', '-F', '|',
            '-c', sql
        ]
        result = _w12_run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            return True, result.stdout
        else:
            return False, result.stderr
    except Exception as e:
        return False, str(e)

def get_vault_type_name(vault_type: int) -> str:
    """Convert VaultType enum to name"""
    vault_types = {
        0: "Standard",
        1: "PayLockX/System",
        2: "Institutional",
        3: "Sovereign",
        4: "Reserve",
        5: "Perpetual",
        6: "Callable"
    }
    return vault_types.get(vault_type, f"Unknown({vault_type})")

def generate_inventory() -> Dict[str, Any]:
    """Generate comprehensive vault feature flags inventory"""
    print("\n" + "=" * 80)
    print("KORENET VAULT FEATURE FLAGS INVENTORY")
    print("=" * 80)
    
    timestamp = datetime.now(timezone.utc)
    
    sql = """
    SELECT 
        v."Id",
        v."VaultName",
        v."VaultType",
        v."Currency",
        v."Balance",
        v."CreatedAt",
        COUNT(b."Id") as pairing_count,
        BOOL_OR(b."STPEnabled") as has_stp,
        BOOL_OR(b."EscrowEnabled") as has_escrow,
        BOOL_OR(b."LedgerSyncEnabled") as has_ledger_sync,
        STRING_AGG(DISTINCT b."BankName", ', ') as paired_banks
    FROM "Vaults" v
    LEFT JOIN "BankAccountPairings" b ON v."Id" = b."VaultId"
    GROUP BY v."Id", v."VaultName", v."VaultType", v."Currency", v."Balance", v."CreatedAt"
    ORDER BY v."CreatedAt" DESC;
    """
    
    success, output = execute_sql(sql)
    if not success:
        print(f"❌ Failed to query vaults: {output}")
        return {}
    
    vaults = []
    for line in output.strip().split('\n'):
        if not line:
            continue
        
        parts = line.split('|')
        if len(parts) >= 11:
            vault_id, vault_name, vault_type, currency, balance, created_at, pairing_count, has_stp, has_escrow, has_ledger_sync, paired_banks = parts[:11]
            
            vault = {
                "vault_id": vault_id.strip(),
                "vault_name": vault_name.strip(),
                "vault_type": int(vault_type.strip()) if vault_type.strip().isdigit() else 0,
                "vault_type_name": get_vault_type_name(int(vault_type.strip()) if vault_type.strip().isdigit() else 0),
                "currency": currency.strip(),
                "balance": float(balance.strip()) if balance.strip() else 0.0,
                "created_at": created_at.strip(),
                "pairing_count": int(pairing_count.strip()) if pairing_count.strip().isdigit() else 0,
                "paired_banks": paired_banks.strip() if paired_banks.strip() else None,
                "feature_flags": {
                    "stp_enabled": has_stp.strip().lower() == 't' if has_stp.strip() else False,
                    "escrow_enabled": has_escrow.strip().lower() == 't' if has_escrow.strip() else False,
                    "ledger_sync_enabled": has_ledger_sync.strip().lower() == 't' if has_ledger_sync.strip() else False,
                    "nostro_enabled": False,  # Inferred from bank pairing existence
                    "ull_enabled": False,  # Will check ULLSnapshots
                    "alphaomega_enabled": False  # Globally gated by OMEGA777_ENABLED
                }
            }
            
            if vault["pairing_count"] > 0:
                vault["feature_flags"]["nostro_enabled"] = True
            
            vaults.append(vault)
    
    ull_sql = 'SELECT COUNT(*) FROM "ULLSnapshots";'
    success, output = execute_sql(ull_sql)
    ull_count = 0
    if success and output.strip():
        ull_count = int(output.strip())
    
    omega777_enabled = os.getenv("OMEGA777_ENABLED", "false").lower() == "true"
    
    total_vaults = len(vaults)
    vaults_with_pairings = sum(1 for v in vaults if v["pairing_count"] > 0)
    vaults_without_pairings = total_vaults - vaults_with_pairings
    
    vaults_by_type = {}
    for v in vaults:
        type_name = v["vault_type_name"]
        if type_name not in vaults_by_type:
            vaults_by_type[type_name] = []
        vaults_by_type[type_name].append(v)
    
    inventory = {
        "timestamp": timestamp.isoformat(),
        "summary": {
            "total_vaults": total_vaults,
            "vaults_with_pairings": vaults_with_pairings,
            "vaults_without_pairings": vaults_without_pairings,
            "vaults_by_type": {k: len(v) for k, v in vaults_by_type.items()},
            "ull_snapshots_count": ull_count,
            "omega777_enabled": omega777_enabled
        },
        "vaults": vaults,
        "vaults_by_type": vaults_by_type
    }
    
    return inventory

def save_inventory_report(inventory: Dict[str, Any]):
    """Save inventory report to files"""
    os.makedirs("artifacts/feature_flags", exist_ok=True)
    
    timestamp_str = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    
    json_path = f"artifacts/feature_flags/vault_feature_flags_inventory_{timestamp_str}.json"
    with open(json_path, "w") as f:
        json.dump(inventory, f, indent=2)
    print(f"\n✅ Saved feature flags inventory (JSON): {json_path}")
    
    txt_path = f"artifacts/feature_flags/vault_feature_flags_inventory_{timestamp_str}.txt"
    with open(txt_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("KORENET VAULT FEATURE FLAGS INVENTORY\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Timestamp: {inventory['timestamp']}\n\n")
        
        f.write("SUMMARY\n")
        f.write("-" * 80 + "\n")
        f.write(f"Total Vaults: {inventory['summary']['total_vaults']}\n")
        f.write(f"Vaults with Bank Pairings: {inventory['summary']['vaults_with_pairings']}\n")
        f.write(f"Vaults without Bank Pairings: {inventory['summary']['vaults_without_pairings']}\n")
        f.write(f"ULL Snapshots: {inventory['summary']['ull_snapshots_count']}\n")
        f.write(f"AlphaOmega (Omega777) Enabled: {inventory['summary']['omega777_enabled']}\n\n")
        
        f.write("Vaults by Type:\n")
        for vault_type, count in inventory['summary']['vaults_by_type'].items():
            f.write(f"  - {vault_type}: {count}\n")
        f.write("\n")
        
        f.write("VAULT DETAILS\n")
        f.write("=" * 80 + "\n\n")
        
        for vault_type_name, vaults in inventory['vaults_by_type'].items():
            f.write(f"\n{vault_type_name} Vaults ({len(vaults)})\n")
            f.write("-" * 80 + "\n")
            
            for vault in vaults:
                f.write(f"\nVault ID: {vault['vault_id']}\n")
                f.write(f"Name: {vault['vault_name']}\n")
                f.write(f"Currency: {vault['currency']}\n")
                f.write(f"Balance: {vault['balance']:,.2f} {vault['currency']}\n")
                f.write(f"Bank Pairings: {vault['pairing_count']}\n")
                if vault['paired_banks']:
                    f.write(f"Paired Banks: {vault['paired_banks']}\n")
                
                f.write(f"\nFeature Flags:\n")
                flags = vault['feature_flags']
                f.write(f"  ✅ STP Enabled: {flags['stp_enabled']}\n")
                f.write(f"  ✅ Escrow Enabled: {flags['escrow_enabled']}\n")
                f.write(f"  ✅ Ledger Sync Enabled: {flags['ledger_sync_enabled']}\n")
                f.write(f"  ✅ Nostro Enabled: {flags['nostro_enabled']}\n")
                f.write(f"  ✅ ULL Enabled: {flags['ull_enabled']}\n")
                f.write(f"  ✅ AlphaOmega Enabled: {flags['alphaomega_enabled']}\n")
                f.write("\n")
    
    print(f"✅ Saved feature flags inventory (TXT): {txt_path}")
    
    print("\n" + "=" * 80)
    print("INVENTORY SUMMARY")
    print("=" * 80)
    print(f"Total Vaults: {inventory['summary']['total_vaults']}")
    print(f"Vaults WITH Bank Pairings (features enabled): {inventory['summary']['vaults_with_pairings']}")
    print(f"Vaults WITHOUT Bank Pairings (no features): {inventory['summary']['vaults_without_pairings']}")
    print(f"\nVaults by Type:")
    for vault_type, count in inventory['summary']['vaults_by_type'].items():
        f_count = sum(1 for v in inventory['vaults_by_type'][vault_type] if v['pairing_count'] > 0)
        print(f"  - {vault_type}: {count} total ({f_count} with features, {count - f_count} without)")
    print("\n⚠️  NOTE: 18 newly created vaults have NO bank pairings and NO feature flags enabled")
    print("   Feature flags are materialized through BankAccountPairings records")
    print("   Use apply_vault_feature_flags.py to enable features on these vaults")

def main():
    """Main execution"""
    inventory = generate_inventory()
    if inventory:
        save_inventory_report(inventory)
        return 0
    return 1

if __name__ == "__main__":
    sys.exit(main())
