"""GAB / Cyrus USD 9,500,000 settlement dispatch — RB-GAB-CYRUS-USD-9500000-001.

Owner instruction (2026-11-07, Bryan Maiden):
  Send USD 9,500,000.00 to the GAB H2H client setup documented in
  KORE_USD_RECEIVING_DETAILS_20261102 (Rev 3):
    - GAB FIAT_CREDIT instruction on the GFS API v1 H2H channel
      (POST /api/v1/fiat/instructions, beneficiary ledger reference
      GAB-LGR-CYRUS-USD-201516062407 = Cyrus Technology (Pty) Ltd).
    - Universal Settlement internal leg for the same amount so KoreNet's
      ledger carries the settlement record (SETTLED_INTERNAL dispatch).

Flow:
  1. Locate-or-create the USD 9.5M escrow settlement leg in Universal
     Settlement (POST /api/universal/settlement).
  2. Submit the GAB FIAT_CREDIT instruction via the signed GFS1 client
     (korenet_infrastructure.banking_rails.aceudo_gab_h2h). Gated by
     ACEUDO_GAB_H2H_ENABLED + a GabSubmissionAuthorization bound to the
     exact payload fingerprint; maker and checker must differ.
  3. Legal sign-off under the owner's roster identity, treasury owner
     override (same basis as RB-OWNER-SETTLEMENT-DISPATCH-001), then
     dispatch-bank-leg -> SETTLED_INTERNAL (internal release + ULL
     broadcast). Does NOT claim an external bank credit: GAB credits its
     ledger only after verifying the external USD receipt, at which point
     settlement evidence is submitted back through the H2H channel.

Idempotent: legs are located by purpose marker; the GAB instruction is
skipped when an audit_trail row already records its submission; sign-off
and dispatch steps skip completed state.

Env: KORENET_SQL_CONNECTION_STRING, KORENET_JWT_SECRET (or JWT_SECRET),
     ACEUDO_GAB_H2H_{SENDER_ID,KEY_ID,SIGNING_KEY_PEM,API_CREDENTIAL,ENABLED},
     GAB_APPROVAL_ENVELOPE_ID, GAB_MAKER, GAB_CHECKER,
     GAB_PNR_ARMED=1, GAB_KILL_SWITCH_CLEAR=1.
Run inside the runbook-executor pod.
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
import urllib.request
from datetime import datetime, timezone

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SHARED = os.path.join(_REPO_ROOT, 'services', 'shared')
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)
try:
    import payment_truth as _pt
except ImportError:  # pragma: no cover - fail closed at point of use
    _pt = None
_PT_DECISIONS = _pt.OutcomeDecisionLog() if _pt is not None else None
from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

# Load the ACEUDO GFS1 client directly by path: the banking_rails package
# __init__ eagerly imports every connector (some need deps absent from the
# executor image), while aceudo_gab_h2h.py is self-contained.
import importlib.util as _ilu  # noqa: E402

_aceudo_path = os.path.join(
    _REPO_ROOT, 'korenet_infrastructure', 'banking_rails',
    'aceudo_gab_h2h.py')
_aceudo_spec = _ilu.spec_from_file_location('aceudo_gab_h2h', _aceudo_path)
_aceudo_mod = _ilu.module_from_spec(_aceudo_spec)
sys.modules[_aceudo_spec.name] = _aceudo_mod
_aceudo_spec.loader.exec_module(_aceudo_mod)

AceudoGabH2HClient = _aceudo_mod.AceudoGabH2HClient
AceudoGabH2HConfig = _aceudo_mod.AceudoGabH2HConfig
GabH2HError = _aceudo_mod.GabH2HError
GabSubmissionAuthorization = _aceudo_mod.GabSubmissionAuthorization
GAB_FIAT_CREDIT_RUNBOOK_ID = _aceudo_mod.GAB_FIAT_CREDIT_RUNBOOK_ID
GAB_RUNBOOK_CONFIRMATION_PHRASES = _aceudo_mod.GAB_RUNBOOK_CONFIRMATION_PHRASES

RUNBOOK_ID = "RB-GAB-CYRUS-USD-9500000-001"
SETTLE_API = ("http://universal-settlement.korenet.svc.cluster.local:8080"
              "/api/universal/settlement")
OPS_API = ("http://universal-settlement.korenet.svc.cluster.local:8080"
           "/api/escrow/ops")
EVIDENCE_DIR = "/var/lib/runbook-executor/evidence/gab_cyrus_usd_9500000"
OWNER_EMAIL = "bryan@korenet.cloud"
OWNER_NAME = "Bryan Maiden"
PURPOSE_MARKER = "GAB-CYRUS-USD-9.5M"

AMOUNT = 9500000.00
CURRENCY = "USD"
KORE_ID = "KORE-GAB-CYRUS-USD-9500000"
GAB_EXTERNAL_REFERENCE = "KORE-CYRUS-USD-9500000-20261102-01"
GAB_IDEMPOTENCY_KEY = "KORE_CYRUS_USD_9500000_20261102_01"
GAB_BENEFICIARY_LEDGER_REF = "GAB-LGR-CYRUS-USD-201516062407"
GAB_INSTRUCTION_AUDIT_ACTION = "GabFiatCreditInstructionSubmitted"

LEG = {
    "koreId": KORE_ID,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "purpose": (f"{PURPOSE_MARKER} USD 9,500,000 -> Cyrus Technology (Pty) Ltd "
                f"via GAB H2H ({GAB_EXTERNAL_REFERENCE}; GAB ledger "
                f"{GAB_BENEFICIARY_LEDGER_REF})"),
    "beneficiary": {
        "accountNumber": "1053638477",
        "accountName": "Cyrus Technology (Pty) Ltd",
        "accountHolderName": "Cyrus Technology (Pty) Ltd",
        "bankName": "Capitec Bank Limited",
        "branchCode": "450105",
        "swiftCode": "CABLZAJJ",
        "currency": "USD",
        "reference": GAB_EXTERNAL_REFERENCE,
    },
}

_ADO_MAP = {"host": "host", "server": "host", "port": "port",
            "database": "dbname", "username": "user", "user id": "user",
            "userid": "user", "password": "password", "pwd": "password",
            "ssl mode": "sslmode", "sslmode": "sslmode",
            "trust server certificate": "trust_server_certificate"}


def _normalize_dsn(raw: str) -> str:
    if ";" not in raw:
        return raw
    parts = {}
    for seg in raw.split(";"):
        if "=" not in seg:
            continue
        k, v = seg.split("=", 1)
        k, v = k.strip().lower(), v.strip()
        if k in _ADO_MAP and v:
            parts[_ADO_MAP[k]] = v
    if "sslmode" in parts:
        parts["sslmode"] = parts["sslmode"].lower()
    return " ".join(
        f"{k}='{v.replace(chr(92), chr(92)*2).replace(chr(39), chr(92)+chr(39))}'"
        for k, v in parts.items() if v)


def mint_token(secret: str, sub: str) -> str:
    now = int(time.time())
    b64 = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    kid = hashlib.sha256(secret.encode()).hexdigest()[:16]
    signing = f"{b64({'alg':'HS256','typ':'JWT','kid':kid})}.{b64({'sub': sub, 'email': sub, 'iss': 'korenet.cloud', 'aud': 'api.korenet.cloud', 'iat': now, 'nbf': now, 'exp': now + 3600})}"
    sig = base64.urlsafe_b64encode(hmac.new(secret.encode(), signing.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    return f"{signing}.{sig}"


def _post(url: str, body: dict, token: str | None = None, timeout: int = 120) -> dict:
    headers = {"Content-Type": "application/json",
               "X-KoreNet-Trace-Id": f"ID-{RUNBOOK_ID}-{uuid.uuid4()}"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=headers, method="POST")
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return {"httpStatus": r.status,
                "body": json.loads(r.read().decode(errors="replace") or "{}")}
    except urllib.error.HTTPError as e:
        return {"httpStatus": e.code,
                "body": None,
                "errorBody": e.read()[:600].decode(errors="replace")}
    except Exception as e:
        return {"httpStatus": 0, "body": None, "errorBody": str(e)[:400]}


def initiate_leg(token: str) -> dict:
    body = {
        "transactionType": "ESCROW_SETTLEMENT",
        "mode": "PRODUCTION",
        "workflow": "FORCED_RELEASE_T0",
        "amount": LEG["amount"],
        "currency": LEG["currency"],
        "purpose": LEG["purpose"],
        "settlementPolicy": "T+0",
        "chargeDetails": "OUR",
        "riskClassification": "owner-settlement",
        "koreId": LEG["koreId"],
        "beneficiary": LEG["beneficiary"],
        "orderingCustomer": {
            "name": "Kore Collective Treasury",
            "account": "KORE-TREASURY-PRIMARY",
            "bank": "Investec Bank Limited",
            "swift": "IVESZAJJ",
        },
        "escrowConfig": {
            "platform": "KoreNet Escrow Framework",
            "contractType": "Multisig Escrow with on-chain anchor + off-chain bank settlement",
            "multisigRequired": 2,
            "signerRoles": ["Treasury_Signer", "Legal_Signer"],
            "releaseConditions": [f"OWNER_INSTRUCTION:{RUNBOOK_ID}"],
        },
    }
    return _post(SETTLE_API, body, token)


def sign_legal(escrow_id: str, token: str) -> dict:
    body = {
        "escrowId": escrow_id,
        "signerName": OWNER_NAME,
        "signerRole": "Legal_Signer",
        "signerEmail": OWNER_EMAIL,
        "timestamp": str(int(time.time())),
        "autoApprove": False,
    }
    resp = _post(f"{OPS_API}/settlement/sign-off", body, token, timeout=60)
    b = resp.get("body") or {}
    return {"ok": bool(b.get("success")), "status": resp.get("httpStatus"),
            "error": b.get("errorMessage") or resp.get("errorBody")}


def apply_treasury_owner_override(cur, escrow_id: str) -> dict:
    require_autonomy(cur, "treasury_owner_override", dialect="mssql")
    # BYPASS remediation: the signer-field override is an internal state
    # change and MUST be preceded by a KoreID-chained InternalOutcomeDecision
    # recorded via OutcomeDecisionLog. Without payment_truth the override
    # cannot be governed — fail closed.
    if _PT_DECISIONS is None or _pt is None:
        raise RuntimeError(
            "payment_truth controls unavailable - refusing ungoverned "
            "treasury owner override (fail-closed)"
        )
    ts = datetime.now(timezone.utc)
    marker = f"OWNER-OVERRIDE|{ts.isoformat()}|{escrow_id}|{OWNER_EMAIL}|{RUNBOOK_ID}"
    decision = _PT_DECISIONS.record(
        decision=_pt.DECISION_ACCEPT_FOR_PURPOSE,
        scope=f"escrow_settlement:{escrow_id}:treasury_owner_override",
        rule_id="KORENET.OWNER_DIRECTED_TREASURY_OVERRIDE",
        rule_version="1",
        decider=OWNER_EMAIL,
        next_authorised_action="none - owner-directed override; dual-control "
        "exception recorded transparently",
        evidence_ref=f"{RUNBOOK_ID}:{escrow_id}:owner-instruction-2026-11-07",
    )
    cur.execute(
        '''UPDATE [escrow].[EscrowSettlements] SET
             "TreasurySignerName"=?, "TreasurySignature"=?,
             "TreasurySignedAt"=?, "UpdatedAt"=?
           WHERE "EscrowId"=?''',
        (f"OWNER OVERRIDE - {OWNER_NAME} ({OWNER_EMAIL})", marker, ts, ts,
         escrow_id))
    cur.execute(
        '''INSERT INTO audit_trail (id, action, entity_id, details, module, timestamp)
           VALUES (?, ?, ?, ?, ?, ?)''',
        (str(uuid.uuid4()), "EscrowTreasuryOwnerOverride", escrow_id,
         json.dumps({
             "escrowId": escrow_id,
             "overrideBy": OWNER_EMAIL,
             "overrideByName": OWNER_NAME,
             "runbookId": RUNBOOK_ID,
             "outcomeDecisionId": decision.decision_id,
             "basis": "direct owner instruction - treasury signer unavailable; "
                      "owner authorised treasury leg as an explicit override",
             "note": "TreasurySignature column carries a self-documenting "
                     "override marker, NOT a LICK signature. Dual-control "
                     "exception recorded transparently per owner instruction.",
         }),
         "escrow-settlement", ts.isoformat()))
    return decision.as_dict()


def dispatch_bank_leg(escrow_id: str, token: str) -> dict:
    resp = _post(f"{OPS_API}/settlement/dispatch-bank-leg",
                 {"escrowId": escrow_id}, token, timeout=120)
    b = resp.get("body") or {}
    return {"ok": bool(b.get("dispatched")) or bool(b.get("skipped")),
            "status": resp.get("httpStatus"),
            "dispatched": b.get("dispatched"), "skipped": b.get("skipped"),
            "reason": b.get("reason"), "error": resp.get("errorBody")}


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _correlation_id_arg() -> str:
    try:
        return sys.argv[sys.argv.index("--correlation-id") + 1].strip()
    except (ValueError, IndexError):
        return ""


def gab_client_and_authorization():
    """Build the GAB client + payload-bound authorization from the environment.

    Returns (client, payload, idempotency_key, authorization) or raises.
    """
    config = AceudoGabH2HConfig.from_env()
    missing = config.missing_fields()
    if missing:
        raise RuntimeError("GAB sender not provisioned; missing: "
                           + ", ".join(missing))
    client = AceudoGabH2HClient(config)
    payload, payload_fp = client.build_fiat_credit_payload(
        external_reference=GAB_EXTERNAL_REFERENCE,
        currency=CURRENCY,
        declared_amount=f"{AMOUNT:.2f}",
        beneficiary_account_number=GAB_BENEFICIARY_LEDGER_REF,
    )
    maker = _env("GAB_MAKER", OWNER_EMAIL)
    checker = _env("GAB_CHECKER")
    envelope = (_env("GAB_APPROVAL_ENVELOPE_ID")
                or _env("KORENET_CORRELATION_ID")
                or _correlation_id_arg())
    pnr = _truthy(_env("GAB_PNR_ARMED"))
    kill_clear = _truthy(_env("GAB_KILL_SWITCH_CLEAR"))
    authorization = GabSubmissionAuthorization(
        runbook_id=GAB_FIAT_CREDIT_RUNBOOK_ID,
        confirmation_phrase=(
            GAB_RUNBOOK_CONFIRMATION_PHRASES[GAB_FIAT_CREDIT_RUNBOOK_ID]
        ),
        approval_envelope_id=envelope,
        payload_fingerprint=payload_fp,
        maker=maker,
        checker=checker,
        pnr_armed=pnr,
        kill_switch_clear=kill_clear,
    )
    problems = authorization.problems(payload_fp)
    if problems:
        raise RuntimeError("GAB submission authorization incomplete: "
                           + "; ".join(problems))
    return client, payload, GAB_IDEMPOTENCY_KEY, authorization


def gab_already_submitted(cur) -> bool:
    cur.execute(
        '''SELECT TOP 1 id FROM audit_trail
           WHERE action=? AND entity_id=?''',
        (GAB_INSTRUCTION_AUDIT_ACTION, GAB_EXTERNAL_REFERENCE))
    return cur.fetchone() is not None


def record_gab_submission(cur, instruction_id: str, gab_status: str) -> None:
    cur.execute(
        '''INSERT INTO audit_trail (id, action, entity_id, details, module, timestamp)
           VALUES (?, ?, ?, ?, ?, ?)''',
        (str(uuid.uuid4()), GAB_INSTRUCTION_AUDIT_ACTION,
         GAB_EXTERNAL_REFERENCE,
         json.dumps({
             "runbookId": RUNBOOK_ID,
             "externalReference": GAB_EXTERNAL_REFERENCE,
             "idempotencyKey": GAB_IDEMPOTENCY_KEY,
             "instructionId": instruction_id,
             "gabStatus": gab_status,
             "amount": f"{AMOUNT:.2f}",
             "currency": CURRENCY,
             "beneficiaryLedgerRef": GAB_BENEFICIARY_LEDGER_REF,
             "note": "Instruction registration only; beneficiary credit "
                     "requires GAB-verified external receipt + evidence.",
         }),
         "aceudo-gab-h2h", datetime.now(timezone.utc).isoformat()))


def submit_gab_instruction(cur, evidence: dict) -> dict:
    if gab_already_submitted(cur):
        return {"skipped": True, "reason": "already submitted (audit_trail)"}
    try:
        client, payload, idem_key, authorization = (
            gab_client_and_authorization())
    except Exception as exc:
        return {"submitted": False, "blocked": str(exc)}
    try:
        response = client.submit_fiat_credit_instruction(
            payload, idem_key, authorization,
            correlation_id=str(uuid.uuid4()))
    except GabH2HError as exc:
        return {"submitted": False,
                "error": exc.code,
                "message": str(exc),
                "gabErrorCode": getattr(exc, "gab_error_code", ""),
                "gabCorrelationId": getattr(exc, "gab_correlation_id", "")}
    body = response.body if isinstance(response.body, dict) else {}
    instruction_id = (body.get("instructionId") or body.get("id") or "")
    record_gab_submission(cur, instruction_id, str(body.get("status", "")))
    return {"submitted": True, "httpStatus": response.status_code,
            "instructionId": instruction_id,
            "gabCorrelationId": response.gab_correlation_id,
            "payloadFingerprint": authorization.payload_fingerprint}


def main() -> int:
    # Owner directive (SCRIPTS remediation): executable live posture — live
    # unless --dry-run is passed explicitly. The standard confirmation phrase
    # gates the live path.
    execute = "--dry-run" not in sys.argv
    if execute:
        _expected = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        if os.environ.get("KORENET_CONFIRMATION_PHRASE", "") != _expected:
            print(
                f"refusing live execution without KORENET_CONFIRMATION_PHRASE={_expected!r}",
                flush=True,
            )
            return 2
    # Idempotency guard (SCRIPTS remediation item C): this settlement must
    # never be initiated/dispatched twice.
    from payment_idempotency import (  # noqa: WPS433
        PaymentAlreadyExecuted,
        PaymentIdempotency,
    )
    _idem = PaymentIdempotency(runbook_id=RUNBOOK_ID)
    _idem_key = _idem.key(PURPOSE_MARKER, {"amount": AMOUNT, "currency": CURRENCY})
    if execute:
        try:
            _idem.assert_not_executed(_idem_key)
        except PaymentAlreadyExecuted as exc:
            print(str(exc), flush=True)
            return 2
    dsn = _sql_connstr("KORENET_SQL_CONNECTION_STRING")
    try:
        secret = open("/tmp/us_jwt").read().strip()
    except OSError:
        secret = os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET")
    if not secret:
        print("no JWT secret available", flush=True)
        return 1
    owner_tok = mint_token(secret, OWNER_EMAIL)

    conn = _sql_connect(dsn)
    conn.autocommit = False
    cur = conn.dict_cursor()

    evidence = {"runbookId": RUNBOOK_ID, "execute": execute,
                "startedAt": datetime.now(timezone.utc).isoformat(),
                "leg": LEG["koreId"], "gab": {}}

    # --- Step 1: locate-or-create the USD 9.5M settlement leg ----------------
    cur.execute(
        '''SELECT TOP 1 "EscrowId","FinalStatus" FROM [escrow].[EscrowSettlements]
           WHERE "Purpose" LIKE ? ORDER BY "CreatedAt" DESC ''',
        (f"%{PURPOSE_MARKER}%",))
    existing = cur.fetchone()
    if existing:
        escrow_id = existing["EscrowId"]
        rec = {"escrowId": escrow_id, "status": existing["FinalStatus"],
               "created": False}
    elif not execute:
        rec = {"created": "WOULD_CREATE", "amount": AMOUNT, "currency": CURRENCY}
        escrow_id = None
    else:
        resp = initiate_leg(owner_tok)
        b = resp.get("body") or {}
        escrow_id = ((b.get("escrow") or {}).get("escrowId")
                     or (b.get("result") or {}).get("escrowId")
                     or b.get("escrowId"))
        rec = {"escrowId": escrow_id, "httpStatus": resp.get("httpStatus"),
               "created": True,
               "error": resp.get("errorBody") or b.get("error")}
        print(f"[initiate] {LEG['koreId']} -> http={resp.get('httpStatus')} "
              f"escrow={escrow_id}", flush=True)
    evidence["legResult"] = rec

    if not execute:
        evidence["gab"] = {"wouldSubmit": {
            "externalReference": GAB_EXTERNAL_REFERENCE,
            "idempotencyKey": GAB_IDEMPOTENCY_KEY,
            "instructionType": "FIAT_CREDIT",
            "currency": CURRENCY,
            "declaredAmount": f"{AMOUNT:.2f}",
            "beneficiaryAccountNumber": GAB_BENEFICIARY_LEDGER_REF,
        }}
        print(json.dumps(evidence, indent=2))
        conn.close()
        return 0

    if rec.get("created") and not escrow_id:
        cur.execute(
            '''SELECT TOP 1 "EscrowId" FROM [escrow].[EscrowSettlements]
               WHERE "Purpose" LIKE ? ORDER BY "CreatedAt" DESC ''',
            (f"%{PURPOSE_MARKER}%",))
        row = cur.fetchone()
        escrow_id = row["EscrowId"] if row else None

    # --- Step 2: GAB FIAT_CREDIT instruction (independent of internal leg) ---
    if escrow_id:
        evidence["gab"] = submit_gab_instruction(cur, evidence)
        conn.commit()
        print(f"[gab-h2h] {json.dumps(evidence['gab'])[:400]}", flush=True)

    if not escrow_id:
        evidence["completedAt"] = datetime.now(timezone.utc).isoformat()
        os.makedirs(EVIDENCE_DIR, exist_ok=True)
        path = os.path.join(EVIDENCE_DIR, f"{RUNBOOK_ID.lower()}.json")
        with open(path, "w") as fh:
            json.dump(evidence, fh, indent=2)
        conn.close()
        print("no escrowId resolved; evidence:", path)
        return 1

    # --- Step 3: legal sign-off (owner identity, roster legal_alternate) -----
    cur.execute(
        '''SELECT "LegalSignature" FROM [escrow].[EscrowSettlements] WHERE "EscrowId"=?''',
        (escrow_id,))
    row = cur.fetchone()
    if row is None:
        print(f"[sign] {escrow_id} not found", flush=True)
    elif row["LegalSignature"]:
        print(f"[sign] {escrow_id} legal already signed - skip", flush=True)
    else:
        res = sign_legal(escrow_id, owner_tok)
        print(f"[sign] {escrow_id} legal ok={res['ok']} {res.get('error') or ''}",
              flush=True)
        evidence["legalSignOff"] = res

    # --- Step 4: treasury owner override ------------------------------------
    cur.execute(
        '''SELECT "TreasurySignature" FROM [escrow].[EscrowSettlements] WHERE "EscrowId"=?''',
        (escrow_id,))
    row = cur.fetchone()
    if row is not None:
        if row["TreasurySignature"]:
            print(f"[override] {escrow_id} treasury already signed - skip",
                  flush=True)
        else:
            evidence["treasuryOverrideDecision"] = (
                apply_treasury_owner_override(cur, escrow_id)
            )
            print(f"[override] {escrow_id} treasury owner override recorded",
                  flush=True)
    conn.commit()

    # --- Step 5: dispatch bank leg -> SETTLED_INTERNAL -----------------------
    res = dispatch_bank_leg(escrow_id, owner_tok)
    print(f"[dispatch] {escrow_id} dispatched={res['dispatched']} "
          f"skipped={res['skipped']} {res.get('reason') or res.get('error') or ''}",
          flush=True)
    evidence["dispatch"] = {"escrowId": escrow_id, **res}
    # Record the execution marker once a bank leg exists — a rerun refuses
    # before re-initiating this settlement.
    _idem.record_executed(_idem_key, {"escrowId": escrow_id})

    # --- Final state ---------------------------------------------------------
    cur.execute(
        '''SELECT "EscrowId","Amount","Currency","FinalStatus","BankCreditConfirmed",
                  "TreasurySignature","LegalSignature","Uetr","BankInstructionReference"
           FROM [escrow].[EscrowSettlements] WHERE "EscrowId" = ?''',
        (escrow_id,))
    row = cur.fetchone()
    if row:
        rec = {k: str(v) for k, v in dict(row).items()}
        rec["treasurySigned"] = bool(rec.get("TreasurySignature"))
        rec["legalSigned"] = bool(rec.get("LegalSignature"))
        evidence["finalState"] = rec
    else:
        evidence["finalState"] = None
    evidence["completedAt"] = datetime.now(timezone.utc).isoformat()
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, f"{RUNBOOK_ID.lower()}.json")
    with open(path, "w") as fh:
        json.dump(evidence, fh, indent=2)
    conn.close()
    print("evidence:", path)
    print(json.dumps(evidence["finalState"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
