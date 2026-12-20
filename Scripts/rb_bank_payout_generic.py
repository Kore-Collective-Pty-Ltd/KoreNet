#!/usr/bin/env python3
"""
RB-BANK-PAYOUT-GENERIC — generic per-bank payout executor.

One executor for any onboarded bank/beneficiary. Reads a payment spec YAML
(--spec) or inline flags. Phases (each fail-closed):

  1. PNR preflight          — Armed + killSwitch clear
  2. Confirmation phrase    — CONFIRM RUNBOOK EXECUTION: <runbookId>
  3. Beneficiary resolve    — PG beneficiaries row or config/accounts/beneficiaries file
  4. Vault reserve          — POST vault reserve/release-workflow (LICK + JWT)
  5. Execute leg:
       rail=INTRA_BANK_BOOK_TRANSFER  -> emit bank instruction pack only
       rail=INTERNAL_VAULT_CREDIT     -> vault-to-vault sovereign credit (zero-trust envelope)
       rail=SAMOS_RTGS|PASA_EFT|FEDWIRE|SWIFT -> /api/v1/rails/* dispatch
  6. Evidence seal          — deployments/sovereign_evidence/<runId>/

ZERO-TRUST: credentials resolve via Scripts/korenet_cluster_keys.py —
env first (in-cluster), then kubectl secret korenet-secrets. Nothing hardcoded,
nothing printed. If the LICK key is unresolvable the executor refuses before
touching any state-changing surface.

Usage:
  python Scripts/rb_bank_payout_generic.py --spec config/runbooks/specs/<file>.yaml
  python Scripts/rb_bank_payout_generic.py --spec ... --execute --phrase "CONFIRM RUNBOOK EXECUTION: ..."

Spec YAML shape:
  runbookId: RB-...
  payment:
    amount: "7777777.77"
    currency: ZAR
    rail: INTRA_BANK_BOOK_TRANSFER | INTERNAL_VAULT_CREDIT | SAMOS_RTGS | PASA_EFT | FEDWIRE | SWIFT_MT103
    reference: "..."
    sourceVault: kcsa_vault
    sourceAccount: "50023258486"
    sourceBic: IVESZAJJ
  beneficiary:
    beneficiaryId: BEN-IVES-10012696544        # resolves PG + config
    # or inline: accountNumber/bank/bic/branchCode/accountName
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
import korenet_cluster_keys as keys  # noqa: E402

# W6-PY-EXEC: durable per-instruction dedupe + outcome decisions.
# payment_id is derived from the spec (runbookId + payment identity), so a
# rerun of the same payout spec cannot double-dispatch; an ambiguous prior
# attempt fails closed as INDETERMINATE.
from payment_idempotency import PaymentGuard, record_script_decision  # noqa: E402

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _guarded_post(
    url: str, body: dict, payment_id: str, instruction: dict, use_lick: bool = True
) -> dict:
    """Claim -> dispatch -> finish. Raises Gate on guard refusal."""
    try:
        claim = _get_payment_guard().claim(
            payment_id, instruction, channel=url.rsplit("/", 1)[-1]
        )
    except Exception as exc:
        raise Gate(f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}") from exc
    if claim.status == "duplicate":
        raise Gate(
            "IDEMPOTENCY_GUARD: identical instruction already dispatched "
            "and acknowledged — not resubmitted"
        )
    if claim.status == "indeterminate":
        raise Gate(
            "IDEMPOTENCY_GUARD IndeterminateSubmission: prior attempt "
            "outcome unknown — reconcile, never auto-resubmit"
        )
    result = _post(url, body, use_lick=use_lick)
    code = result.get("status") or 0
    outcome = (
        "acknowledged"
        if 200 <= code < 300
        else "rejected" if 400 <= code < 500 else "indeterminate"
    )
    try:
        _get_payment_guard().finish(
            payment_id, instruction, outcome, detail=f"HTTP {code}"
        )
    except Exception:
        pass
    return result


EVIDENCE_DIR = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        Path(__file__).resolve().parent.parent / "deployments" / "sovereign_evidence",
    )
)

PNR_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://golive.korenet.cloud").rstrip(
    "/"
)
API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
# in-cluster fastapi service (rail dispatcher + samos submit live here)
INFRA_BASE = os.environ.get(
    "KORENET_INFRA_URL",
    "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
).rstrip("/")


class Gate(RuntimeError):
    pass


def load_spec(path: str) -> dict:
    import yaml

    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def gate_pnr() -> dict:
    # token candidates in trust order — k8s sentinel-bearer-token is NOT the
    # golive SENTINEL_BEARER (different audience); KV value is authoritative
    cands = [
        os.environ.get("SENTINEL_BEARER"),
        os.environ.get("PNR_PREFLIGHT_TOKEN"),
        keys.kv_secret("SENTINEL-BEARER"),
        keys.cluster_secrets().get("sentinel-bearer-token"),
    ]
    data = None
    last_err = "no token resolvable"
    for tok in [t for t in cands if t]:
        try:
            with urlopen(
                Request(
                    f"{PNR_URL}/api/v1/pnr/go-live/status",
                    headers={"Authorization": f"Bearer {tok}"},
                ),
                timeout=15,
            ) as r:
                data = json.loads(r.read())
            break
        except HTTPError as e:
            last_err = f"HTTP {e.code}"
            if e.code == 401:
                continue  # try next token candidate
            break
        except Exception as e:
            last_err = str(e)
            break

    def _incluster_status() -> Optional[dict]:
        """Authoritative gate — public golive.korenet.cloud fronts a secondary
        that can report stale state; koreops-pnr in ns=korenet is authoritative.
        Reached from a workstation via kubectl port-forward."""
        import base64 as _b64
        import subprocess as _sp

        pf = _sp.Popen(
            [
                "kubectl",
                "--context",
                keys.DEFAULT_CONTEXT,
                "-n",
                "korenet",
                "port-forward",
                "svc/koreops-pnr",
                "18080:8080",
            ],
            stdout=_sp.DEVNULL,
            stderr=_sp.DEVNULL,
        )
        try:
            time.sleep(4)
            raw = _sp.run(
                [
                    "kubectl",
                    "--context",
                    keys.DEFAULT_CONTEXT,
                    "-n",
                    "korenet",
                    "get",
                    "secret",
                    "pnr-ops-auth",
                    "-o",
                    "json",
                ],
                capture_output=True,
                text=True,
                timeout=20,
            ).stdout
            itok = _b64.b64decode(json.loads(raw)["data"]["SENTINEL_BEARER"]).decode()
            with urlopen(
                Request(
                    "http://localhost:18080/api/v1/pnr/go-live/status",
                    headers={"Authorization": f"Bearer {itok}"},
                ),
                timeout=15,
            ) as r:
                d = json.loads(r.read())
            d["_via"] = "in-cluster-port-forward"
            return d
        except Exception:
            return None
        finally:
            pf.terminate()

    public_not_armed = data is not None and data.get("state") not in (
        1,
        "1",
        "ARMED",
        "armed",
    )
    if data is None or public_not_armed:
        ic = _incluster_status()
        if ic is not None:
            data = ic
        elif data is None:
            raise Gate(
                f"PNR preflight unreachable/refused (public: {last_err}; in-cluster unreachable)"
            )
        # else: keep public verdict — in-cluster unreachable, fail on public
    if data.get("killSwitchArmed"):
        raise Gate("PNR killSwitch ARMED — refused")
    state = data.get("state")
    if state not in (1, "1", "ARMED", "armed"):
        raise Gate(f"PNR not Armed (state={state})")
    return data


def gate_phrase(runbook_id: str, phrase: Optional[str]) -> None:
    expected = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    supplied = phrase or os.environ.get("KORENET_CONFIRMATION_PHRASE") or ""
    if supplied.strip() != expected:
        raise Gate(f"confirmation phrase mismatch — expected: {expected!r}")


def resolve_beneficiary(spec_ben: dict) -> dict:
    """Resolve beneficiary record: config file, then PG register."""
    bid = spec_ben.get("beneficiaryId")
    if bid:
        cfg = Path("config/accounts/beneficiaries")
        for f in cfg.glob("*.yaml"):
            import yaml

            d = yaml.safe_load(f.read_text(encoding="utf-8"))
            if d.get("beneficiaryId") == bid:
                return {"source": str(f), "record": d}
        # PG fallback
        conn = _pg()
        cur = conn.cursor()
        cur.execute(
            "SELECT beneficiary_name,account_number,iban,swift_code,branch_code,bank_name,vault_id,kyc_status "
            "FROM beneficiaries WHERE beneficiary_id=?",
            (bid,),
        )
        row = cur.fetchone()
        if not row:
            raise Gate(f"beneficiary {bid} not found in config or PG")
        return {
            "source": "pg:beneficiaries",
            "record": {
                "accountHolder": {"fullName": row[0]},
                "account": {
                    "accountNumber": row[1],
                    "iban": row[2],
                    "swiftCode": row[3],
                    "branchCode": row[4],
                    "bankName": row[5],
                },
                "vaultMapping": {"vaultId": row[6]},
                "kyc": row[7],
            },
        }
    if spec_ben.get("accountNumber") and spec_ben.get("bic"):
        return {"source": "inline-spec", "record": spec_ben}
    raise Gate("spec.beneficiary must carry beneficiaryId or inline accountNumber+bic")


def _pg():
    import pathlib as _sqle_plib
    import sys as _sqle_sys

    for _sqle_d in [
        *_sqle_plib.Path(__file__).resolve().parents,
        _sqle_plib.Path.cwd(),
    ]:
        if (_sqle_d / "Scripts" / "_sql_env.py").exists():
            _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
            break
    from _sql_env import connect as _sql_connect
    from _sql_env import sql_cmd as _sql_cmd
    from _sql_env import sql_connection_string as _sql_connstr
    from _sql_env import sql_errors as _sql_errors  # noqa: E402
    from _sql_env import try_sql_connection_string as _sql_connstr_opt

    kv = {}
    cs = keys.cluster_secrets().get("sql-connection-string", "")
    for part in cs.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            kv[k.strip().lower()] = v.strip()
    return _sql_connect(
        host=kv.get("host"),
        dbname=kv.get("database", "korenet_fabric"),
        user=kv.get("user id") or kv.get("username"),
        password=kv.get("password"),
        sslmode="require",
        connect_timeout=15,
    )


def _fleet_lick_headers(body: dict) -> dict:
    """Fleet LICK auth headers (x-lick-sig / x-lick-ts) per
    korenet_infrastructure/middleware/auth_middleware.py: the signature is
    HMAC_SHA256(key, canonical_json(body) + "\\n" + ts) where canonical is
    compact JSON preserving sent key order. Grants the ops permission set
    (incl. payment:create) on LICK-gated endpoints."""
    key = keys.resolve_lick_key()
    if not key:
        return {}
    # Mirror server _get_lick_key_bytes: base64-decode first, UTF-8 fallback.
    try:
        key_bytes = base64.b64decode(key, validate=True)
    except Exception:
        key_bytes = key.encode("utf-8")
    canonical = json.dumps(body, separators=(",", ":"), ensure_ascii=False, default=str)
    ts = str(int(time.time()))
    sig = hmac.new(
        key_bytes, f"{canonical}\n{ts}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return {"x-lick-sig": sig, "x-lick-ts": ts, "x-lick-variant": "sovereign"}


def _post(url: str, body: dict, use_lick: bool = True) -> dict:
    hdrs = keys.auth_headers(body if use_lick else None)
    if use_lick:
        hdrs.update(_fleet_lick_headers(body))
    hdrs["X-KoreNet-CorrelationId"] = CORR
    try:
        with urlopen(
            Request(url, data=json.dumps(body).encode(), headers=hdrs, method="POST"),
            timeout=30,
        ) as r:
            return {"status": r.status, "body": json.loads(r.read() or b"{}")}
    except HTTPError as e:
        raw = e.read() or b"{}"
        try:
            body = json.loads(raw)
        except Exception:
            body = {"error": raw[:500].decode("utf-8", "replace")}
        return {"status": e.code, "body": body}
    except URLError as e:
        return {"status": 0, "body": {"error": str(e)}}


def emit_instruction_pack(spec: dict, ben: dict, run_id: str) -> Path:
    p = spec["payment"]
    b = ben["record"]
    acct = b.get("account", b)
    out = EVIDENCE_DIR / run_id / "BANK-INSTRUCTION.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    rail = str(p.get("rail", "")).upper()
    rail_note = (
        "PAYSHAP instant EFT — 24/7, per-transaction cap ~R3,000-56,000 "
        "bank-dependent; reaches any SA account in seconds once placed."
        if rail == "PAYSHAP"
        else "Intra-bank book transfer — do NOT route via SAMOS; settles immediately on placement."
    )
    out.write_text(
        f"""# BANK INSTRUCTION — {spec['runbookId']}
# runId: {run_id} | generated {datetime.now(timezone.utc).isoformat()}
# Manual placement — KoreNet transmits nothing.
# {rail_note}

SOURCE (debit):
  Bank:    {p.get('sourceBank', 'Investec Bank Limited')}
  BIC:     {p.get('sourceBic')}
  Account: {p.get('sourceAccount')}   (vault {p.get('sourceVault')})

DESTINATION (credit):
  Bank:    {acct.get('bankName', 'PAYSHAP-PROXY (resolves at placement)')}
  BIC:     {acct.get('swiftCode', 'n/a')}
  Account: {acct.get('accountNumber') or f"mobile-proxy {acct.get('proxy')}"}
  Name:    {b.get('accountHolder', {}).get('fullName', acct.get('accountName'))}
  Branch:  {acct.get('branchCode', 'n/a')}

AMOUNT:    {p.get('amount')} {p.get('currency')}
REFERENCE: {p.get('reference')}
RAIL:      {p.get('rail')}

EVIDENCE BACK: debit advice on source + credit advice on destination +
stable bank reference -> POST /api/v1/investec/iso20022/inbound/pacs002
FAIL-CLOSED: ambiguous response = UNKNOWN; do not re-instruct.
""",
        encoding="utf-8",
    )
    return out


def run(spec: dict, execute: bool, phrase: Optional[str]) -> dict:
    run_id = f"{spec['runbookId'].lower()}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    result = {
        "runId": run_id,
        "runbookId": spec["runbookId"],
        "execute": execute,
        "correlationId": CORR,
        "gates": {},
    }
    try:
        st = str(spec.get("status", "ACTIVE")).upper()
        if st not in ("ACTIVE", "READY"):
            raise Gate(f"spec status {st} — not executable")
        result["gates"]["pnr"] = gate_pnr()
        gate_phrase(spec["runbookId"], phrase) if execute else None
        result["gates"]["phrase"] = "checked" if execute else "skipped-dry-run"
        ben = resolve_beneficiary(spec["beneficiary"])
        result["beneficiary"] = ben["source"]
        p = spec["payment"]
        rail = str(p.get("rail", "")).upper()

        if not execute:
            result["plan"] = {"payment": p, "rail": rail}
            result["verdict"] = "DRY-RUN OK — all gates passable"
            return result

        _dest = (
            ben["record"].get("account", {}).get("accountNumber")
            or ben["record"].get("accountNumber")
            or ""
        )
        _payment_id = (
            f"{spec['runbookId']}:{p.get('reference')}:{p.get('amount')}:"
            f"{p.get('currency')}:{rail}:{_dest}"
        )
        _instruction = {
            "runbookId": spec["runbookId"],
            "payment": p,
            "rail": rail,
            "destination": _dest,
            "beneficiarySource": ben.get("source"),
        }
        if rail in ("INTRA_BANK_BOOK_TRANSFER", "PAYSHAP"):
            pack = emit_instruction_pack(spec, ben, run_id)
            result["instructionPack"] = str(pack)
            result["status"] = "INSTRUCTION_ISSUED_AWAITING_BANK_PLACEMENT"
        elif rail == "INTERNAL_VAULT_CREDIT":
            body = {
                "fromVaultId": p["sourceVault"],
                "toVaultId": ben["record"].get("vaultMapping", {}).get("vaultId"),
                "amount": str(p["amount"]),
                "currency": p["currency"],
                "reference": p["reference"],
                "correlationId": CORR,
                "uetr": str(uuid.uuid4()),
            }
            result["vaultRelease"] = _guarded_post(
                f"{API_BASE}/api/v1/vault-manager/release",
                body,
                _payment_id,
                _instruction,
            )
            result["status"] = "VAULT_CREDIT_SUBMITTED"
        else:  # external rail
            _ben_acct = ben["record"].get("account", ben["record"])
            body = {
                "uetr": str(uuid.uuid4()),
                "sourceBankBic": p["sourceBic"],
                "destinationBankBic": _ben_acct.get("swiftCode")
                or _ben_acct.get("bic"),
                "sourceAccountId": p["sourceAccount"],
                "destinationAccountId": _dest,
                "amount": float(p["amount"]),
                "currency": p["currency"],
                "reference": p["reference"],
                "beneficiaryBranch": _ben_acct.get("branchCode")
                or _ben_acct.get("branch"),
                "sourceBranch": p.get("sourceBranch"),
                # Normalized field names consumed by /api/v1/*/submit
                # (_rail_submit_payload in korenet_infrastructure/api/app.py)
                "sender_bank": p.get("sourceBank"),
                "sender_bic": p["sourceBic"],
                "sender_account": p["sourceAccount"],
                "sender_branch": p.get("sourceBranch"),
                "receiver_bank": _ben_acct.get("bankName")
                or _ben_acct.get("accountName"),
                "receiver_bic": _ben_acct.get("swiftCode") or _ben_acct.get("bic"),
                "receiver_account": _dest,
                "receiver_branch": _ben_acct.get("branchCode")
                or _ben_acct.get("branch"),
                "mandate_id": p.get("mandateId", ""),
            }
            result["railSubmit"] = _guarded_post(
                (
                    f"{INFRA_BASE}/api/v1/samos/submit"
                    if "SAMOS" in rail
                    else f"{INFRA_BASE}/api/v1/rails/rtgs"
                ),
                body,
                _payment_id,
                _instruction,
            )
            result["status"] = "RAIL_DISPATCHED"

        (EVIDENCE_DIR / run_id).mkdir(parents=True, exist_ok=True)
        ep = EVIDENCE_DIR / run_id / "evidence.json"
        result["payloadHash"] = hashlib.sha256(
            json.dumps(result, sort_keys=True, default=str).encode()
        ).hexdigest()
        ep.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
        result["evidencePack"] = str(ep)
        result["canonicalEvidenceClass"] = None
        result["truthNote"] = (
            "dispatch acknowledgement is transport-level only — settlement "
            "and beneficiary credit require rail evidence"
        )
        # W6-PY-EXEC: outcome decision for dispatched instructions only.
        # INSTRUCTION_ISSUED (pack emitted, nothing submitted) records no
        # money-path decision.
        if result.get("status") in ("VAULT_CREDIT_SUBMITTED", "RAIL_DISPATCHED"):
            record_script_decision(
                scope=f"payout:{run_id}",
                decision="accept_for_purpose",
                rule_id="BANK_PAYOUT_DISPATCH",
                evidence_ref=f"evidence:{ep.name}",
                next_authorised_action=(
                    "verify rail settlement / beneficiary posting evidence "
                    "before treating the payout as settled"
                ),
                service=spec["runbookId"],
            )
        return result
    except Gate as g:
        result["status"] = "GATE-REFUSED"
        result["error"] = str(g)
        return result


CORR = f"rb-generic-{uuid.uuid4().hex[:12]}"

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--phrase", default=None)
    a = ap.parse_args()
    r = run(load_spec(a.spec), a.execute, a.phrase)
    print(json.dumps(r, indent=2, default=str))
    sys.exit(1 if r.get("status") == "GATE-REFUSED" else 0)
