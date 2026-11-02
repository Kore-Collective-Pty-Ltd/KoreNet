#!/usr/bin/env python3
"""PayPack777 v7.7.7 for the two ZAR Eswatini resends (2026-10-21).

Uses the canonical Scripts/paypack777_template.py, patched at load time so
status fields reflect the TRUE execution state: DISPATCHED at the hand-off
boundary, internal posting and bank credit pending. The canonical template
hardcodes "SETTLED / POSTED" — none of these payments is settled, so every
status string comes from the payment record instead. The pack embeds the
verbatim MT103 that was actually dispatched, not a regenerated one.

Output: deliverables/zar-esw-paypack-v777-20261021/
"""
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(REPO, "deliverables", "zar-esw-paypack-v777-20261021")
TEMPLATE_SRC = os.path.join(REPO, "Scripts", "paypack777_template.py")

# ---- load template with honest-status patches -------------------------------
src = open(TEMPLATE_SRC, encoding="utf-8").read()
PATCHES = [
    (
        '["Status:", "SETTLED / POSTED"],',
        '["Status:", payment.get("status_summary", "SETTLED / POSTED")],',
    ),
    (
        '["APO State:", "SPENDABLE (internal system of record)"],',
        '["APO State:", payment.get("apo_state", "SPENDABLE (internal system of record)")],',
    ),
    (
        "mt103 = generate_mt103(payment)",
        'mt103 = payment.get("mt103_raw") or generate_mt103(payment)',
    ),
    (
        "<DbtrAgt><FinInstnId><BICFI>{payment['sender_bic']}</BICFI></FinInstnId></DbtrAgt>",
        "<DbtrAgt><FinInstnId><BICFI>{payment.get('ordering_bic', payment['sender_bic'])}</BICFI></FinInstnId></DbtrAgt>",
    ),
    (
        '["Status:", "SETTLED / POSTED / SPENDABLE (KoreNet record)"],',
        '["Status:", payment.get("slip_status", "SETTLED / POSTED / SPENDABLE (KoreNet record)")],',
    ),
    (
        '["Status:", "POSTED | GL POSTED"],',
        '["Status:", payment.get("sender_ledger_status", "POSTED | GL POSTED")],',
    ),
    (
        '["Status:", "INTERNAL CREDIT POSTED — bank-side evidence pending"],',
        '["Status:", payment.get("receiver_ledger_status", "INTERNAL CREDIT POSTED — bank-side evidence pending")],',
    ),
]
for old, new in [
    ('["Settled:", payment["settled_at"]],', '["Dispatched:", payment["settled_at"]],'),
]:
    src = src.replace(old, new)
for old, new in PATCHES:
    if old not in src:
        sys.exit(f"PATCH ANCHOR NOT FOUND: {old}")
    src = src.replace(old, new, 1)

patched_path = os.path.join(HERE, "paypack777_template_dispatch.py")
with open(patched_path, "w", encoding="utf-8") as f:
    f.write(src)
spec = importlib.util.spec_from_file_location(
    "paypack777_template_dispatch", patched_path
)
tmpl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tmpl)

# ---- payment records (from dispatch_receipt_zar_esw.json + dispatched MT103) --
receipt = json.load(
    open(os.path.join(HERE, "dispatch_receipt_zar_esw.json"), encoding="utf-8")
)
now = "2026-10-21"

LEG_EXTRA = {
    "PAY-20261021-4F3B9CACF590": {
        "trn": "STTL-202610210325121195",
        "bank": "Swazi Bank (Eswatini Bank)",
        "branch": "Mbabane (770001)",
        "address": "P O Box 336, Mbabane",
        "evidence": "verified vs Eswatini Bank account confirmation letter 2026-10-01",
        "beneficiary_id": "",
    },
    "PAY-20261021-08CC2F66A793": {
        "trn": "STTL-2026102103251245b3",
        "bank": "Swazi Bank",
        "branch": "770000",
        "address": "Eswatini",
        "evidence": "beneficiary details per owner instruction; no bank letter on file",
        "beneficiary_id": "ID 8202211200401",
    },
}

G, A, W = "#00ff41", "#ffd700", "#ff9500"


def console_lines(leg):
    return (
        [
            [f"$ korenet transfer dispatch --ref {leg['pay_ref']}", G],
            [f"  amount         {leg['amount']}", G],
            [f"  beneficiary    {leg['beneficiary']}", G],
            ["  funding        FNB nostro at Investec 50023258486 (ZAR)", G],
            ["  ordering       IVESZAJJXXX -> corr ABSAZAJJXXX", G],
            ["  receiver       SDSBSZMB  (Swazi Bank, Eswatini)", G],
            [f"  resend-of      {leg['orig_ref']} (SZL, 2026-10-02)", G],
        ],
        [
            [f"$ POST /api/v1/swift/mt103/dispatch  (LICK-signed)", A],
            [f"  uetr           {leg['uetr']}", A],
            [f"  requestId      {leg['body']['requestId']}", A],
            [
                f"  handOff        {leg['body']['handOff']} ({leg['body']['variant']})",
                A,
            ],
            [f"  receivedAt     {leg['body']['receivedAt']}", A],
            ["  HTTP 202 ACCEPTED", A],
        ],
        [
            [f"  status         DISPATCHED — hand-off boundary accepted", G],
            ["  bank ack       PENDING — MT910/camt.054 awaited", W],
            ["  nostro stmt    PENDING — external evidence awaited", W],
            ["  finality       NONE claimed — T+0 is the rail target, not a fact", W],
            [f"  tracker        /api/v1/transfers/status?uetr={leg['uetr']}", G],
        ],
    )


payments = []
for leg in receipt["legs"]:
    extra = LEG_EXTRA[leg["pay_ref"]]
    mt103_raw = open(
        os.path.join(HERE, f"MT103_{leg['pay_ref']}.txt"), encoding="utf-8"
    ).read()
    before, during, after = console_lines(leg)
    payments.append(
        {
            "name": f"ZAR Resend - {leg['beneficiary'].title()}",
            "transfer_id": leg["pay_ref"],
            "instruction_id": leg["instruction_id"],
            "trn": extra["trn"],
            "txn_id": leg["body"]["requestId"],
            "uetr": leg["uetr"],
            "kore_id": leg["body"]["koreId"],
            "correlation_id": leg["body"]["requestId"],
            "amount": leg["amount"].replace(" ZAR", ""),
            "currency": "ZAR",
            "symbol": "R",
            "beneficiary": leg["beneficiary"],
            "account": {
                "PAY-20261021-4F3B9CACF590": "77402012822",
                "PAY-20261021-08CC2F66A793": "77402433728",
            }[leg["pay_ref"]],
            "bank": extra["bank"],
            "swift": "SDSBSZMB",
            "branch": extra["branch"],
            "country": "ESWATINI",
            "from_vault": "INVESTEC-NOSTRO-50023258486",
            "from_account": "50023258486",
            "sender_bic": "KORENETHAXXX",
            "ordering_bic": "IVESZAJJXXX",
            "network": "SWIFT MT103 dispatch (KoreNet hand-off)",
            "settlement": "T+0 (rail target — not yet bank-confirmed)",
            "correspondent": "ABSAZAJJXXX",
            "settled_at": leg["body"]["receivedAt"],
            "posted_at": "PENDING — internal posting not yet recorded",
            "status_summary": "DISPATCHED — hand-off accepted, bank credit pending",
            "apo_state": "PENDING (no internal posting recorded for this resend)",
            "slip_status": "DISPATCHED — hand-off recorded; settlement NOT confirmed",
            "sender_ledger_status": "DISPATCH RECORDED — internal GL posting pending",
            "receiver_ledger_status": "PENDING — no credit evidence",
            "value_date": now,
            "bank_contact": f"Swazi Bank, Mbabane — beneficiary {leg['beneficiary']}, "
            f"account per :59: ({extra['evidence']})",
            "resync_label": "ZAR RESEND DISPATCH — STEP LOG",
            "resync_steps": [
                ["mt103 dispatch POST /api/v1/swift/mt103/dispatch", "202", "—"],
                ["hand-off recorded", "DISPATCHED", leg["body"]["requestId"][:13]],
                ["bank ack / credit evidence", "PENDING", "—"],
            ],
            "audit_rows": [
                [
                    "2026-10-02",
                    f"Original SZL instruction issued ({leg['orig_ref']}) — "
                    f"SZL {leg['amount'].replace(' ZAR', '')} same beneficiary",
                ],
                [
                    "2026-10-21",
                    "Owner directive: resend as ZAR T+0 from Investec-venue "
                    "ZAR nostro 50023258486 (SZL:ZAR at par)",
                ],
                [
                    "2026-10-21T03:25Z",
                    "MT103 built, LICK-signed, POSTed to "
                    "/api/v1/swift/mt103/dispatch",
                ],
                [
                    "2026-10-21T03:25Z",
                    f"HTTP 202 — DISPATCHED, requestId " f"{leg['body']['requestId']}",
                ],
                [
                    "PENDING",
                    "ACK_BENEFICIARY_CREDITED — awaiting bank-side credit evidence",
                ],
            ],
            "preack_status": "RECORDED — KoreNet API hand-off acknowledged (HTTP 202)",
            "ack_status": "PENDING — awaiting beneficiary bank credit evidence",
            "anchor_rows": [
                ["Dispatch requestId:", leg["body"]["requestId"]],
                ["Hand-off:", f"{leg['body']['handOff']} ({leg['body']['variant']})"],
                ["Original SZL ref:", leg["orig_ref"]],
            ],
            "ledger_sync_note": "Dispatch hand-off recorded at API boundary; "
            "internal ledger posting pending",
            "ledger_merge_note": "Pending — no merge evidence for this resend",
            "gpi_status": "DISPATCHED — hand-off accepted; bank ack pending",
            "black_before": before,
            "black_during": during,
            "black_after": after,
            "mt103_raw": mt103_raw,
        }
    )

meta = {
    "purpose": "ZAR resend (T+0 rail target) of two 2026-10-02 SZL Eswatini payments",
    "funding": "FNB-owned ZAR nostro held at Investec, account 50023258486",
    "ordering_bic": "IVESZAJJXXX",
    "dispatch_surface": "POST https://api.korenet.cloud/api/v1/swift/mt103/dispatch",
    "state_note": "DISPATCHED = hand-off boundary acceptance. Not settlement; "
    "not beneficiary credit. Bank evidence pending.",
    "generated_by": "deliverables/mt799-format-test-20261021/generate_paypacks_zar_esw.py",
}

if __name__ == "__main__":
    os.chdir(REPO)  # template resolves letterhead relative to repo root
    tmpl.render_paypack777(payments, OUT_DIR, meta)
