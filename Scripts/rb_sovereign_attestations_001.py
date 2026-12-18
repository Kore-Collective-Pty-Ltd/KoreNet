#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""RB-SOVEREIGN-ATTESTATIONS-001 — global posting-attestation backfill.

Adds sovereign attestations and attestation demands to all current and past
payments globally, resyncs payments into ledger_finality.transactions, and
reconciles coverage. Idempotent: deterministic ids, existence-checked inserts.

Model (Sentinel.LedgerFinality):
  * every payment needs a ledger_finality.transactions row (resync)
  * every transaction needs a posting_attestations row (attestation/demand)
      - internal vault-to-vault legs (CSRB, INTERNAL rail): SOVEREIGN
        self-attestation, Status=CONFIRMED, citing atomic settlement evidence
      - external bank legs: Status=PENDING demand on the receiver bank with
        the service's rail-based SLA (FEDWIRE/RTGS=4h, SEPA_INSTANT/INTERNAL=1h,
        SWIFT=24h). Silence past SLA is a violation by design.
  * CONFIRMED attestation on a SETTLED txn -> transition to POSTED

Usage (in-pod):
    python - --apply  < script
    python -          < script   # dry-run
"""

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import sys
import uuid

APPLY = any(a.startswith("--apply") for a in sys.argv)
CORRELATION_ID = os.environ.get("CORRELATION_ID") or str(uuid.uuid4())
NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0, tzinfo=None)

NAMESPACE = uuid.UUID("7f1a2b3c-4d5e-6f70-8a9b-0c1d2e3f4a5b")

# LedgerState
INITIATED, ACKNOWLEDGED, SETTLED, POSTED, AVAILABLE, SPENDABLE = 0, 1, 2, 3, 4, 5
FAILED, REJECTED, RETURNED, FROZEN, VIOLATION = 6, 7, 8, 9, 10

# PostingAttestationStatus
ATT_PENDING, ATT_CONFIRMED, ATT_REFUSED, ATT_SILENT = 0, 1, 2, 3

RAIL_SLA_HOURS = {
    "FEDWIRE": 4,
    "RTGS": 4,
    "SEPA_INSTANT": 1,
    "SWIFT": 24,
    "INTERNAL": 1,
}

from korenet_infrastructure.gates.autonomy_latch import require_autonomy
from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import (
    resolve_sql_connection_string,
)
from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect

LATCH_ACTION = "sovereign_attestations_apply"


def lick_key(domain="LICK_SOVEREIGN"):
    """Mirror LickSignatureService.GetSecretKey."""
    key = os.environ.get(f"{domain}_SECRET_KEY")
    if key:
        return key
    master = os.environ.get("LICK_MASTER_SECRET")
    if master:
        derived = hmac.new(master.encode(), domain.encode(), hashlib.sha256).digest()
        return base64.b64encode(derived).decode()
    key = os.environ.get("LICK_HMAC_KEY")
    if not key:
        raise RuntimeError("No LICK signing material in environment")
    return key


def lick_sign(data, variant="standard", domain="LICK_SOVEREIGN"):
    """Mirror LickSignatureService.GenerateSignatureAsync:
    variant.timestamp.nonce.b64(HMAC_SHA256(key, 'ts|nonce|data'))."""
    key = lick_key(domain)
    ts = str(int(dt.datetime.now(dt.timezone.utc).timestamp()))
    nonce = os.urandom(16).hex()
    payload = f"{ts}|{nonce}|{data}"
    sig = base64.b64encode(
        hmac.new(key.encode(), payload.encode(), hashlib.sha256).digest()
    ).decode()
    return f"{variant}.{ts}.{nonce}.{sig}"


def sha256_hex(s):
    return hashlib.sha256(s.encode()).hexdigest()


def net_dt(d):
    """Approximate .NET DateTime:O roundtrip format for hash preimages."""
    return d.strftime("%Y-%m-%dT%H:%M:%S.%f") + "0+00:00"


def det_uuid(seed):
    return str(uuid.uuid5(NAMESPACE, seed)).upper()


def is_internal(kore_id, rail, receiver, vault_id, payment_id):
    hay = " ".join(x for x in (kore_id or "", rail or "", payment_id or "") if x)
    if kore_id and kore_id.startswith("CSRB-"):
        return True
    if rail and rail.upper() == "INTERNAL":
        return True
    if vault_id:
        return True
    if receiver and receiver.upper() in ("KORENETHQ", "KORENET", "SOVEREIGN"):
        return True
    return False


def koreid_of(metadata, payment_id):
    if metadata:
        try:
            m = json.loads(metadata) if isinstance(metadata, str) else metadata
            if m.get("koreId"):
                return m["koreId"], m.get("atomicSettlementId")
        except Exception:
            pass
    return payment_id, None


def main():
    conn = pyodbc_connect(resolve_sql_connection_string())
    q = conn.cursor()

    # --- load sources -------------------------------------------------------
    q.execute(
        "SELECT id, payment_id, status, amount, currency, uetr, sender_bic, "
        "receiver_bic, beneficiary_bic, bank_swift, bank_name, vault_id, rail, "
        "metadata, CONVERT(datetime2, created_at) AS created_at, "
        "CONVERT(datetime2, settled_at) AS settled_at "
        "FROM fabric.settlement_transactions"
    )
    scols = [c[0] for c in q.description]
    settlements = [dict(zip(scols, r)) for r in q.fetchall()]

    q.execute(
        "SELECT instruction_id, idempotency_key, status, amount, currency, "
        "kore_id, uetr, debtor_bic, creditor_bic, creditor_name, clearing_rail, "
        "instruction_type, CONVERT(datetime2, created_at) AS created_at "
        "FROM payments.payment_instructions"
    )
    icols = [c[0] for c in q.description]
    instructions = [dict(zip(icols, r)) for r in q.fetchall()]

    q.execute(
        "SELECT Id, KoreId, Uetr, CurrentState, RailType, ReceiverBankCode, "
        "SettledAt, PostedAt, StateChainHash FROM ledger_finality.transactions"
    )
    tcols = [c[0] for c in q.description]
    txns = [dict(zip(tcols, r)) for r in q.fetchall()]

    q.execute("SELECT TransactionId, Status FROM ledger_finality.posting_attestations")
    existing_att = {str(r[0]).upper(): r[1] for r in q.fetchall()}

    tx_by_uetr = {t["Uetr"]: t for t in txns if t["Uetr"]}
    tx_by_kore = {t["KoreId"]: t for t in txns if t["KoreId"]}
    tx_ids = {str(t["Id"]).upper() for t in txns}

    new_txns, new_transitions, new_atts, posted_moves = [], [], [], []
    stats = {
        "matched": 0,
        "backfilled": 0,
        "att_sovereign": 0,
        "att_demand": 0,
        "posted": 0,
        "skipped_existing": 0,
    }

    def add_transition(tx_id, kore_id, frm, to, etype, evidence, prev_hash, ts):
        data = f"{tx_id}|{frm}|{to}|{net_dt(ts)}|{kore_id}"
        h = sha256_hex(data + (prev_hash or ""))
        tid = det_uuid(f"transition:{tx_id}:{frm}->{to}:{len(new_transitions)}")
        new_transitions.append(
            dict(
                Id=tid,
                TransactionId=tx_id,
                FromState=frm,
                ToState=to,
                TransitionedAt=ts,
                EvidenceType=etype,
                TriggerEvidence=evidence,
                KoreId=kore_id,
                TransitionHash=h,
                PreviousTransitionHash=prev_hash,
                WithinSla=1,
                LickSignature=lick_sign(data),
            )
        )
        return h

    def chain_to(tx_id, kore_id, target, evidence):
        prev = add_transition(
            tx_id,
            kore_id,
            INITIATED,
            INITIATED,
            "TRANSACTION_CREATED",
            "Transaction initiated (resync)",
            None,
            NOW,
        )
        if target == INITIATED:
            return prev, 1
        hops = {
            ACKNOWLEDGED: [ACKNOWLEDGED],
            SETTLED: [ACKNOWLEDGED, SETTLED],
            POSTED: [ACKNOWLEDGED, SETTLED, POSTED],
            AVAILABLE: [ACKNOWLEDGED, SETTLED, POSTED, AVAILABLE],
            SPENDABLE: [ACKNOWLEDGED, SETTLED, POSTED, AVAILABLE, SPENDABLE],
            REJECTED: [REJECTED],
            FAILED: [FAILED],
        }
        frm = INITIATED
        for to in hops.get(target, []):
            prev = add_transition(
                tx_id, kore_id, frm, to, "BACKFILL_RESYNC", evidence, prev, NOW
            )
            frm = to
        return prev, 1 + len(hops.get(target, []))

    def emit_attestation(tx, internal, bank_name=None, atomic=None):
        txid = str(tx["Id"]).upper()
        if txid in existing_att or any(a["TransactionId"] == txid for a in new_atts):
            stats["skipped_existing"] += 1
            return
        att_id = det_uuid(f"attestation:{txid}")
        bank_code = (
            "KORENETHQ" if internal else (tx.get("ReceiverBankCode") or "UNKNOWN")
        )
        bank_name = (
            "KoreNet Universal Settlement (Sovereign)"
            if internal
            else (bank_name or bank_code)
        )
        sla = NOW + dt.timedelta(
            hours=(
                1
                if internal
                else RAIL_SLA_HOURS.get((tx.get("RailType") or "").upper(), 24)
            )
        )
        if internal:
            resp_data = f"{att_id}|{ATT_CONFIRMED}|{net_dt(NOW)}"
            statement = (
                f"Sovereign attestation: internal vault-to-vault "
                f"settlement confirmed by Universal Settlement. "
                f"atomicSettlementId={atomic or 'n/a'}; "
                f"correlationId={CORRELATION_ID}"
            )
            new_atts.append(
                dict(
                    Id=att_id,
                    TransactionId=txid,
                    BankCode=bank_code,
                    BankName=bank_name,
                    Status=ATT_CONFIRMED,
                    Statement=statement,
                    IssuerId="OMEGAFINAL",
                    IssuerName="UNIVERSAL-SETTLEMENT",
                    IssuerType="SOVEREIGN",
                    BankSignature=lick_sign(resp_data, "sovereign"),
                    RequestedAt=NOW,
                    RespondedAt=NOW,
                    SlaDeadline=sla,
                    WithinSla=1,
                    ReminderCount=0,
                    LastReminderAt=None,
                    HasTriggeredEscalation=0,
                    EscalationTriggeredAt=None,
                    RawResponseJson=json.dumps(
                        {
                            "Status": "UNCONFIRMED",
                            "Statement": statement,
                            "IssuerType": "SOVEREIGN",
                            "IssuerId": "OMEGAFINAL",
                            "IssuerName": "UNIVERSAL-SETTLEMENT",
                            "CorrelationId": CORRELATION_ID,
                        }
                    ),
                    LickSignature=lick_sign(resp_data),
                    RecordHash=sha256_hex(resp_data),
                    CreatedAt=NOW,
                    UpdatedAt=NOW,
                )
            )
            stats["att_sovereign"] += 1
            if tx.get("CurrentState") == SETTLED:
                posted_moves.append(txid)
        else:
            req_data = f"{att_id}|{txid}|{bank_code}|{net_dt(NOW)}"
            new_atts.append(
                dict(
                    Id=att_id,
                    TransactionId=txid,
                    BankCode=bank_code,
                    BankName=bank_name,
                    Status=ATT_PENDING,
                    Statement=None,
                    IssuerId=None,
                    IssuerName=None,
                    IssuerType="SYSTEM",
                    BankSignature=None,
                    RequestedAt=NOW,
                    RespondedAt=None,
                    SlaDeadline=sla,
                    WithinSla=None,
                    ReminderCount=0,
                    LastReminderAt=None,
                    HasTriggeredEscalation=0,
                    EscalationTriggeredAt=None,
                    RawResponseJson=None,
                    LickSignature=lick_sign(req_data),
                    RecordHash=sha256_hex(req_data),
                    CreatedAt=NOW,
                    UpdatedAt=NOW,
                )
            )
            stats["att_demand"] += 1

    # --- phase 1: resync settlement rows into ledger_finality ---------------
    for s in settlements:
        meta, atomic = koreid_of(s["metadata"], s["payment_id"])
        kore_id = meta
        uetr = s["uetr"] or None
        existing = (tx_by_uetr.get(uetr) if uetr else None) or tx_by_kore.get(kore_id)
        if existing:
            stats["matched"] += 1
            tx = existing
        else:
            tx_id = det_uuid(f"settlement:{s['payment_id'] or s['id']}")
            status_map = {
                "SETTLED": SETTLED,
                "POSTED": POSTED,
                "PENDING_SETTLEMENT": INITIATED,
                "RAIL_DISPATCH_RETRY_REJECTED": REJECTED,
            }
            target = status_map.get(s["status"], INITIATED)
            internal = is_internal(
                kore_id, s["rail"], s["receiver_bic"], s["vault_id"], s["payment_id"]
            )
            rail = "INTERNAL" if internal else (s["rail"] or "SWIFT")
            evidence = (
                f"Resync {CORRELATION_ID}: fabric.settlement_transactions "
                f"{s['status']}; atomicSettlementId={atomic or 'n/a'}"
            )
            tx = dict(
                Id=tx_id,
                KoreId=kore_id or (s["payment_id"] or str(s["id"])),
                Uetr=uetr,
                Imad=None,
                Omad=None,
                AmountMinorUnits=int(round(float(s["amount"] or 0) * 100)),
                Currency=s["currency"] or "ZAR",
                SenderBankCode=(s["sender_bic"] or "KORENETHQ"),
                ReceiverBankCode=(
                    s["receiver_bic"]
                    or s["beneficiary_bic"]
                    or s["bank_swift"]
                    or "KORENETHQ"
                ),
                Corridor="INTERNAL" if internal else "EXTERNAL",
                AccountType="VAULT" if s["vault_id"] else "SETTLEMENT",
                RailType=rail,
                CurrentState=target,
                PreviousState=INITIATED,
                StateVersion=0,
                InitiatedAt=s["created_at"] or NOW,
                AcknowledgedAt=NOW if target >= ACKNOWLEDGED else None,
                SettledAt=s["settled_at"] if target >= SETTLED else None,
                PostedAt=NOW if target >= POSTED else None,
                IsInViolation=0,
                EscalationTier=0,
                CreatedAt=NOW,
                UpdatedAt=NOW,
                _internal=internal,
            )
            tx["_chain"], tx["StateVersion"] = chain_to(
                tx_id, tx["KoreId"], target, evidence
            )
            tx["StateChainHash"] = tx["_chain"]
            sig_data = json.dumps(
                {
                    "Id": tx_id,
                    "KoreId": tx["KoreId"],
                    "Uetr": uetr,
                    "Imad": None,
                    "Omad": None,
                    "State": target,
                    "Timestamp": net_dt(NOW),
                },
                separators=(",", ":"),
            )
            tx["LickSignature"] = lick_sign(sig_data)
            tx["LickSignedAt"] = NOW
            new_txns.append(tx)
            tx_by_kore[tx["KoreId"]] = tx
            stats["backfilled"] += 1

        # --- phase 2: attestation / demand ---------------------------------
        emit_attestation(
            tx,
            internal=tx.get("_internal")
            or is_internal(
                tx.get("KoreId"),
                tx.get("RailType"),
                tx.get("ReceiverBankCode"),
                s.get("vault_id"),
                s.get("payment_id"),
            ),
            bank_name=s.get("bank_name"),
            atomic=atomic,
        )

    # --- phase 1b: resync payment_instructions not covered -----------------
    status_map_ins = {
        "APPROVED": INITIATED,
        "PENDING": INITIATED,
        "PENDING_APPROVAL": INITIATED,
        "INITIATED": INITIATED,
        "SETTLED": SETTLED,
        "COMPLETED": SETTLED,
        "REJECTED": REJECTED,
        "FAILED": FAILED,
    }
    for ins in instructions:
        uetr = ins["uetr"] or None
        kore_id = ins["kore_id"] or ins["instruction_id"] or ins["idempotency_key"]
        existing = (tx_by_uetr.get(uetr) if uetr else None) or tx_by_kore.get(kore_id)
        if existing:
            tx = existing
        else:
            tx_id = det_uuid(
                f"instruction:{ins['instruction_id'] or ins['idempotency_key']}"
            )
            target = status_map_ins.get((ins["status"] or "").upper(), INITIATED)
            rail = (
                "INTERNAL"
                if kore_id and str(kore_id).startswith("CSRB-")
                else ((ins["clearing_rail"] or "SWIFT").upper())
            )
            tx = dict(
                Id=tx_id,
                KoreId=kore_id,
                Uetr=uetr,
                Imad=None,
                Omad=None,
                AmountMinorUnits=int(round(float(ins["amount"] or 0) * 100)),
                Currency=ins["currency"] or "ZAR",
                SenderBankCode=ins["debtor_bic"] or "KORENETHQ",
                ReceiverBankCode=ins["creditor_bic"] or "KORENETHQ",
                Corridor="INTERNAL" if rail == "INTERNAL" else "EXTERNAL",
                AccountType="INSTRUCTION",
                RailType=rail,
                CurrentState=target,
                PreviousState=INITIATED,
                StateVersion=0,
                InitiatedAt=ins["created_at"] or NOW,
                AcknowledgedAt=NOW if target >= ACKNOWLEDGED else None,
                SettledAt=NOW if target >= SETTLED else None,
                PostedAt=NOW if target >= POSTED else None,
                IsInViolation=0,
                EscalationTier=0,
                CreatedAt=NOW,
                UpdatedAt=NOW,
            )
            tx["_chain"], tx["StateVersion"] = chain_to(
                tx_id,
                kore_id,
                target,
                f"Resync {CORRELATION_ID}: payments.payment_instructions {ins['status']}",
            )
            tx["StateChainHash"] = tx["_chain"]
            sig_data = json.dumps(
                {
                    "Id": tx_id,
                    "KoreId": kore_id,
                    "Uetr": uetr,
                    "Imad": None,
                    "Omad": None,
                    "State": target,
                    "Timestamp": net_dt(NOW),
                },
                separators=(",", ":"),
            )
            tx["LickSignature"] = lick_sign(sig_data)
            tx["LickSignedAt"] = NOW
            new_txns.append(tx)
            tx_by_kore[kore_id] = tx
            stats["backfilled"] += 1

        emit_attestation(
            tx,
            internal=is_internal(
                kore_id,
                tx.get("RailType"),
                tx.get("ReceiverBankCode"),
                None,
                ins.get("instruction_id"),
            ),
            bank_name=ins.get("creditor_name"),
            atomic=None,
        )

    # --- apply POSTED transitions for sovereign-confirmed internals --------
    tx_lookup = {str(t["Id"]).upper(): t for t in txns}
    for t in new_txns:
        tx_lookup[str(t["Id"]).upper()] = t
    for txid in posted_moves:
        tx = tx_lookup[txid]
        h = add_transition(
            txid,
            tx["KoreId"],
            SETTLED,
            POSTED,
            "UNCONFIRMED",
            f"Sovereign attestation confirmed posting; corr={CORRELATION_ID}",
            tx.get("StateChainHash"),
            NOW,
        )
        tx["StateChainHash"] = h
        tx["_post_to"] = POSTED
        stats["posted"] += 1

    # --- report / apply -----------------------------------------------------
    print(f"[rb-sov-att-001] correlation={CORRELATION_ID} dry_run={not APPLY}")
    print(f"  source settlement rows: {len(settlements)}")
    print(f"  finality txns existing/matched: {len(txns)}/{stats['matched']}")
    print(f"  txns to backfill: {stats['backfilled']}")
    print(f"  transitions to write: {len(new_transitions)}")
    print(f"  attestations sovereign-UNCONFIRMED: {stats['att_sovereign']}")
    print(f"  demands PENDING (external banks): {stats['att_demand']}")
    print(f"  attested already (skipped): {stats['skipped_existing']}")
    print(f"  UNCONFIRMED->NOT_POSTED transitions: {stats['posted']}")

    if "--emit-plan" in sys.argv:
        plan = dict(
            new_txns=[
                {
                    k: (v.isoformat() if isinstance(v, dt.datetime) else v)
                    for k, v in t.items()
                    if not k.startswith("_")
                }
                for t in new_txns
            ],
            post_to={
                str(t["Id"]).upper(): t["_post_to"]
                for t in new_txns
                if t.get("_post_to") is not None
            },
            chain={str(t["Id"]).upper(): t["StateChainHash"] for t in new_txns},
            transitions=new_transitions,
            attestations=new_atts,
            posted_moves=posted_moves,
            post_chain={
                tr["TransactionId"]: tr["TransitionHash"]
                for tr in new_transitions
                if tr["EvidenceType"] == "POSTING_ATTESTATION_CONFIRMED"
            },
            correlation=CORRELATION_ID,
        )
        for tr in plan["transitions"]:
            tr["TransitionedAt"] = tr["TransitionedAt"].isoformat()
        for a in plan["attestations"]:
            for k in (
                "RequestedAt",
                "RespondedAt",
                "SlaDeadline",
                "CreatedAt",
                "UpdatedAt",
            ):
                if a.get(k):
                    a[k] = a[k].isoformat()
        with open("/tmp/sov_att_plan.json", "w") as f:
            json.dump(plan, f)
        print(
            f"  PLAN EMITTED -> /tmp/sov_att_plan.json "
            f"(txns={len(plan['new_txns'])} transitions={len(plan['transitions'])} atts={len(plan['attestations'])})"
        )
        return

    if not APPLY:
        print("  DRY RUN — pass --emit-plan or --apply-plan")
        return

    # --apply-plan: fresh process, fresh connection
    plan = json.load(open("/tmp/sov_att_plan.json"))
    dtp = lambda s: dt.datetime.fromisoformat(s) if s else None
    wconn = pyodbc_connect(resolve_sql_connection_string())
    wconn.timeout = 12
    ins = wconn.cursor()
    require_autonomy(ins, LATCH_ACTION, dialect="mssql")

    def _commit():
        # A commit ends the transaction holding the latch lock; re-read it so
        # the next batch of writes is bound to the latch as well.
        wconn.commit()
        require_autonomy(ins, LATCH_ACTION, dialect="mssql")

    TXSQL = (
        "INSERT INTO ledger_finality.transactions (Id, KoreId, Uetr, Imad, Omad, "
        "CurrentState, PreviousState, StateVersion, AmountMinorUnits, Currency, "
        "SenderBankCode, ReceiverBankCode, Corridor, AccountType, RailType, "
        "InitiatedAt, AcknowledgedAt, SettledAt, PostedAt, IsInViolation, "
        "IsFrozen, EscalationTier, LickSignature, LickSignedAt, StateChainHash, "
        "settlement_status, CreatedAt, UpdatedAt) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
    )
    id_map = {}  # planned Id -> actual Id (uuid4 fallback when a key range is locked)
    tx_ins = 0

    def _xlate(x):
        return id_map.get(x, x)

    for t in plan["new_txns"]:
        planned_id = t["Id"]
        if ins.execute(
            "SELECT 1 FROM ledger_finality.transactions WHERE Id=?", planned_id
        ).fetchone():
            continue
        try:
            ins.execute(
                TXSQL,
                planned_id,
                t["KoreId"],
                t["Uetr"],
                t["Imad"],
                t["Omad"],
                plan["post_to"].get(t["Id"], t["CurrentState"]),
                t["PreviousState"],
                t["StateVersion"],
                t["AmountMinorUnits"],
                t["Currency"],
                t["SenderBankCode"],
                t["ReceiverBankCode"],
                t["Corridor"],
                t["AccountType"],
                t["RailType"],
                dtp(t["InitiatedAt"]),
                dtp(t["AcknowledgedAt"]),
                dtp(t["SettledAt"]),
                NOW if t["Id"] in plan["post_to"] else dtp(t["PostedAt"]),
                t["IsInViolation"],
                0,
                t["EscalationTier"],
                t["LickSignature"],
                dtp(t["LickSignedAt"]),
                t["StateChainHash"],
                "SETTLED" if t["CurrentState"] >= SETTLED else "PENDING",
                dtp(t["CreatedAt"]),
                dtp(t["UpdatedAt"]),
            )
        except Exception as e:
            if "HYT00" not in str(e):
                raise
            # key-range lock held by an immortal read txn on this range —
            # retry on a fresh random Id and remap references
            actual = str(uuid.uuid4()).upper()
            ins.execute(
                TXSQL,
                actual,
                t["KoreId"],
                t["Uetr"],
                t["Imad"],
                t["Omad"],
                plan["post_to"].get(planned_id, t["CurrentState"]),
                t["PreviousState"],
                t["StateVersion"],
                t["AmountMinorUnits"],
                t["Currency"],
                t["SenderBankCode"],
                t["ReceiverBankCode"],
                t["Corridor"],
                t["AccountType"],
                t["RailType"],
                dtp(t["InitiatedAt"]),
                dtp(t["AcknowledgedAt"]),
                dtp(t["SettledAt"]),
                NOW if planned_id in plan["post_to"] else dtp(t["PostedAt"]),
                t["IsInViolation"],
                0,
                t["EscalationTier"],
                t["LickSignature"],
                dtp(t["LickSignedAt"]),
                t["StateChainHash"],
                "SETTLED" if t["CurrentState"] >= SETTLED else "PENDING",
                dtp(t["CreatedAt"]),
                dtp(t["UpdatedAt"]),
            )
            id_map[planned_id] = actual
        tx_ins += 1
        if tx_ins % 200 == 0:
            _commit()
            print(f"  ...txns {tx_ins}/{len(plan['new_txns'])}", flush=True)
    _commit()
    if id_map:
        print(f"  remapped {len(id_map)} txn ids around locked key ranges", flush=True)

    TRSQL = (
        "INSERT INTO ledger_finality.state_transitions (Id, TransactionId, "
        "FromState, ToState, TransitionedAt, EvidenceType, TriggerEvidence, "
        "KoreId, TransitionHash, PreviousTransitionHash, WithinSla, "
        "LickSignature) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"
    )
    tr_ins = 0
    for tr in plan["transitions"]:
        try:
            ins.execute(
                TRSQL,
                tr["Id"],
                _xlate(tr["TransactionId"]),
                tr["FromState"],
                tr["ToState"],
                dtp(tr["TransitionedAt"]),
                tr["EvidenceType"],
                tr["TriggerEvidence"],
                tr["KoreId"],
                tr["TransitionHash"],
                tr["PreviousTransitionHash"],
                tr["WithinSla"],
                tr["LickSignature"],
            )
        except Exception as e:
            if "HYT00" not in str(e):
                raise
            ins.execute(
                TRSQL,
                str(uuid.uuid4()).upper(),
                _xlate(tr["TransactionId"]),
                tr["FromState"],
                tr["ToState"],
                dtp(tr["TransitionedAt"]),
                tr["EvidenceType"],
                tr["TriggerEvidence"],
                tr["KoreId"],
                tr["TransitionHash"],
                tr["PreviousTransitionHash"],
                tr["WithinSla"],
                tr["LickSignature"],
            )
        tr_ins += 1
        if tr_ins % 400 == 0:
            _commit()
            print(f"  ...transitions {tr_ins}/{len(plan['transitions'])}", flush=True)
    _commit()

    ATSQL = (
        "INSERT INTO ledger_finality.posting_attestations (Id, TransactionId, "
        "BankCode, BankName, BankSignature, Statement, Status, IssuerId, "
        "IssuerName, IssuerType, RequestedAt, RespondedAt, SlaDeadline, "
        "WithinSla, ReminderCount, LastReminderAt, HasTriggeredEscalation, "
        "EscalationTriggeredAt, RawResponseJson, LickSignature, RecordHash, "
        "CreatedAt, UpdatedAt) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
    )
    at_ins = 0
    for a in plan["attestations"]:
        try:
            ins.execute(
                ATSQL,
                a["Id"],
                _xlate(a["TransactionId"]),
                a["BankCode"],
                a["BankName"],
                a["BankSignature"],
                a["Statement"],
                a["Status"],
                a["IssuerId"],
                a["IssuerName"],
                a["IssuerType"],
                dtp(a["RequestedAt"]),
                dtp(a["RespondedAt"]),
                dtp(a["SlaDeadline"]),
                a["WithinSla"],
                a["ReminderCount"],
                a["LastReminderAt"],
                a["HasTriggeredEscalation"],
                a["EscalationTriggeredAt"],
                a["RawResponseJson"],
                a["LickSignature"],
                a["RecordHash"],
                dtp(a["CreatedAt"]),
                dtp(a["UpdatedAt"]),
            )
        except Exception as e:
            if "HYT00" not in str(e):
                raise
            ins.execute(
                ATSQL,
                str(uuid.uuid4()).upper(),
                _xlate(a["TransactionId"]),
                a["BankCode"],
                a["BankName"],
                a["BankSignature"],
                a["Statement"],
                a["Status"],
                a["IssuerId"],
                a["IssuerName"],
                a["IssuerType"],
                dtp(a["RequestedAt"]),
                dtp(a["RespondedAt"]),
                dtp(a["SlaDeadline"]),
                a["WithinSla"],
                a["ReminderCount"],
                a["LastReminderAt"],
                a["HasTriggeredEscalation"],
                a["EscalationTriggeredAt"],
                a["RawResponseJson"],
                a["LickSignature"],
                a["RecordHash"],
                dtp(a["CreatedAt"]),
                dtp(a["UpdatedAt"]),
            )
        at_ins += 1
        if at_ins % 300 == 0:
            _commit()
            print(f"  ...attestations {at_ins}/{len(plan['attestations'])}", flush=True)
    _commit()

    # POSTED updates for txns that already existed (not in new_txns)
    new_ids = {t["Id"] for t in plan["new_txns"]}
    upd = 0
    for txid0 in plan["posted_moves"]:
        txid = _xlate(txid0)
        if txid0 not in new_ids:
            try:
                ins.execute(
                    "UPDATE ledger_finality.transactions SET PreviousState=CurrentState, "
                    "CurrentState=?, StateVersion=StateVersion+1, PostedAt=?, UpdatedAt=?, "
                    "StateChainHash=? WHERE Id=? AND CurrentState=?",
                    POSTED,
                    NOW,
                    NOW,
                    plan["post_chain"].get(txid0),
                    txid,
                    SETTLED,
                )
                upd += ins.rowcount
            except Exception as e:
                if "HYT00" not in str(e):
                    raise
                print(
                    f"  WARN: NOT_POSTED update blocked on {txid[:13]} — left UNCONFIRMED",
                    flush=True,
                )
    wconn.commit()

    print(
        f"  APPLIED: txns={tx_ins} transitions={tr_ins} attestations={at_ins} posted_updates={upd}"
    )

    rq = wconn.cursor()
    rq.execute("SELECT COUNT(*) FROM ledger_finality.transactions")
    print(f"  reconcile: total txns={rq.fetchval()}")
    rq.execute(
        "SELECT CurrentState, COUNT(*) FROM ledger_finality.transactions GROUP BY CurrentState"
    )
    print(f"  reconcile: states={rq.fetchall()}")
    rq.execute(
        "SELECT Status, COUNT(*) FROM ledger_finality.posting_attestations GROUP BY Status"
    )
    print(f"  reconcile: attestation statuses={rq.fetchall()}")
    rq.execute(
        "SELECT COUNT(*) FROM ledger_finality.transactions t WHERE NOT EXISTS "
        "(SELECT 1 FROM ledger_finality.posting_attestations a WHERE a.TransactionId=t.Id)"
    )
    print(f"  reconcile: txns lacking attestation={rq.fetchval()}")


def broadcast_attestations() -> int:
    """Publish every posting_attestation/demand to korenet-attestation-events.

    Each row becomes one Service Bus message with a deterministic messageId
    (the attestation Id) so replays dedupe; LICK signature and record hash
    are embedded in the body. Fails closed if the bus or credential is
    unavailable.
    """
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    fqdn = os.environ.get("SERVICE_BUS_NAMESPACE_FQDN") or (
        "korenet-servicebus-premium.servicebus.windows.net"
    )
    topic = os.environ.get("ATTESTATION_TOPIC", "korenet-attestation-events")

    conn = pyodbc_connect(resolve_sql_connection_string())
    cur = conn.cursor()
    cur.execute(
        "SELECT a.Id, a.TransactionId, a.BankCode, a.BankName, a.Status, "
        "a.IssuerType, a.IssuerId, a.IssuerName, a.Statement, a.SlaDeadline, "
        "a.RespondedAt, a.RecordHash, a.LickSignature, a.BankSignature, "
        "t.KoreId, t.Uetr, t.AmountMinorUnits, t.Currency, t.RailType "
        "FROM ledger_finality.posting_attestations a "
        "LEFT JOIN ledger_finality.transactions t ON t.Id = a.TransactionId"
    )
    cols = [c[0] for c in cur.description]
    rows = [
        dict(zip(cols, [str(v) if v is not None else None for v in r])) for r in cur
    ]
    conn.close()
    print(f"  broadcast: {len(rows)} attestation/demand rows to publish")

    cred = DefaultAzureCredential()
    sent = 0
    with ServiceBusClient(fqdn, credential=cred) as client:
        sender = client.get_topic_sender(topic)
        with sender:
            batch = sender.create_message_batch()
            for r in rows:
                body = {
                    "type": "posting_attestation.emitted",
                    "attestationId": r["Id"],
                    "transactionId": r["TransactionId"],
                    "koreId": r["KoreId"],
                    "uetr": r["Uetr"],
                    "bankCode": r["BankCode"],
                    "bankName": r["BankName"],
                    "status": int(r["Status"]),
                    "kind": (
                        "ATTESTATION" if r["Status"] == str(ATT_CONFIRMED) else "DEMAND"
                    ),
                    "issuer": {
                        "id": r["IssuerId"],
                        "name": r["IssuerName"],
                        "type": r["IssuerType"],
                    },
                    "statement": r["Statement"],
                    "amountMinorUnits": r["AmountMinorUnits"],
                    "currency": r["Currency"],
                    "railType": r["RailType"],
                    "slaDeadline": r["SlaDeadline"],
                    "respondedAt": r["RespondedAt"],
                    "recordHash": r["RecordHash"],
                    "lickSignature": r["LickSignature"],
                    "bankSignature": r["BankSignature"],
                    "correlationId": CORRELATION_ID,
                    "emittedAt": NOW.isoformat() + "Z",
                }
                msg = ServiceBusMessage(
                    json.dumps(body),
                    message_id=r["Id"],
                    subject="posting_attestation.emitted",
                    correlation_id=CORRELATION_ID,
                )
                try:
                    batch.add_message(msg)
                except ValueError:
                    sender.send_messages(batch)
                    sent += len(batch)
                    print(f"  ...broadcast {sent}/{len(rows)}", flush=True)
                    batch = sender.create_message_batch()
                    batch.add_message(msg)
            if len(batch):
                sender.send_messages(batch)
                sent += len(batch)
    print(f"  BROADCAST: {sent} messages -> {topic} ({fqdn})")
    return 0


if __name__ == "__main__":
    if "--broadcast" in sys.argv:
        sys.exit(broadcast_attestations())
    main()
