#!/usr/bin/env python3
"""PayPack777 v7.7.7 for the USD 477,777,777.77 dispatch to Khadija Islam
Perfume Trading L.L.C at Emirates Islamic Bank (MEBLAEADXXX).

Dispatched 2026-10-21 via /api/v1/swift/mt103/dispatch — funded from the FNB
nostro held at Investec (50023258486), routed via FNB (FIRNZAJJXXX) per owner
directive. Status fields reflect the true state: DISPATCHED at the hand-off
boundary; bank credit evidence pending.

Output: deliverables/globalpi-eib-477m-paypack-v777/
"""
import importlib.util
import json
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(REPO, "deliverables", "globalpi-eib-477m-paypack-v777")
TEMPLATE_SRC = os.path.join(REPO, "Scripts", "paypack777_template.py")

src = open(TEMPLATE_SRC, encoding="utf-8").read()
PATCHES = [
    ('["GL Posted:", f"{payment[\'posted_at\']} — glPosted=1"],',
     '["GL Posted:", f"{payment[\'posted_at\']} {payment.get(\'gl_posted_note\', \'— glPosted=1\')}"],'),
    ('["Status:", "SETTLED / POSTED"],',
     '["Status:", payment.get("status_summary", "SETTLED / POSTED")],'),
    ('["APO State:", "SPENDABLE (internal system of record)"],',
     '["APO State:", payment.get("apo_state", "SPENDABLE (internal system of record)")],'),
    ('mt103 = generate_mt103(payment)',
     'mt103 = payment.get("mt103_raw") or generate_mt103(payment)'),
    ('<DbtrAgt><FinInstnId><BICFI>{payment[\'sender_bic\']}</BICFI></FinInstnId></DbtrAgt>',
     '<DbtrAgt><FinInstnId><BICFI>{payment.get(\'ordering_bic\', payment[\'sender_bic\'])}</BICFI></FinInstnId></DbtrAgt>'),
    ('["Status:", "SETTLED / POSTED / SPENDABLE (KoreNet record)"],',
     '["Status:", payment.get("slip_status", "SETTLED / POSTED / SPENDABLE (KoreNet record)")],'),
    ('["Status:", "POSTED | GL POSTED"],',
     '["Status:", payment.get("sender_ledger_status", "POSTED | GL POSTED")],'),
    ('["Status:", "INTERNAL CREDIT POSTED — bank-side evidence pending"],',
     '["Status:", payment.get("receiver_ledger_status", "INTERNAL CREDIT POSTED — bank-side evidence pending")],'),
    ('["Settled:", payment["settled_at"]],',
     '[payment.get("exec_time_label", "Dispatched") + ":", payment["settled_at"]],'),
]
for old, new in PATCHES:
    if old not in src:
        sys.exit(f"PATCH ANCHOR NOT FOUND: {old}")
    src = src.replace(old, new)

patched_path = os.path.join(HERE, "paypack777_template_prepared.py")
with open(patched_path, "w", encoding="utf-8") as f:
    f.write(src)
spec = importlib.util.spec_from_file_location("paypack777_template_prepared", patched_path)
tmpl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tmpl)

receipt = json.load(open(os.path.join(HERE, "dispatch_receipt_477m_eib.json"),
                         encoding="utf-8"))
body = receipt["result"]["body"]
mt103_raw = open(os.path.join(HERE, f"MT103_{receipt['pay_ref']}.txt"),
                 encoding="utf-8").read()

G, A, W, R = "#00ff41", "#ffd700", "#ff9500", "#ff5555"
UETR = receipt["uetr"]

before = [
    ["$ korenet transfer dispatch --ref " + receipt["pay_ref"], G],
    ["  amount         USD 477,777,777.77 (T+0 target)", G],
    ["  beneficiary    KHADIJA ISLAM PERFUME TRADING L.L.C", G],
    ["  account        AE100340003708501517102", G],
    ["  receiver       MEBLAEADXXX — Emirates Islamic Bank, Dubai", G],
    ["  funding        FNB nostro at Investec 50023258486", G],
    ["  route          IVESZAJJXXX -> cover FIRNZAJJXXX -> MEBLAEADXXX", G],
]
during = [
    ["$ POST /api/v1/swift/mt103/dispatch  (LICK-signed)", A],
    [f"  uetr           {UETR}", A],
    [f"  requestId      {body['requestId']}", A],
    [f"  handOff        {body['handOff']} ({body['variant']})", A],
    [f"  receivedAt     {body['receivedAt']}", A],
    ["  HTTP 202 ACCEPTED — status DISPATCHED", A],
]
after = [
    ["  status         DISPATCHED — hand-off boundary accepted", G],
    ["  bank ack       PENDING — MT910/camt.054 awaited", W],
    ["  nostro stmt    PENDING — external evidence awaited", W],
    ["  finality       NONE claimed — T+0 is the rail target", W],
    ["  caveat         USD wire funded from ZAR-denominated nostro;", W],
    ["                 cover/FX handling sits with the servicing bank", W],
    [f"  tracker        /api/v1/transfers/status?uetr={UETR}", G],
]

payment = {
    "name": "USD 477.8M - Khadija Islam Perfume Trading",
    "transfer_id": receipt["pay_ref"],
    "instruction_id": receipt["instruction_id"],
    "trn": receipt["trn"],
    "txn_id": body["requestId"],
    "uetr": UETR,
    "kore_id": body["koreId"],
    "correlation_id": body["requestId"],
    "amount": "477,777,777.77",
    "currency": "USD",
    "symbol": "$",
    "beneficiary": "KHADIJA ISLAM PERFUME TRADING L.L.C",
    "account": "AE100340003708501517102",
    "bank": "Emirates Islamic Bank PJSC",
    "swift": "MEBLAEADXXX",
    "branch": "Head Office, Dubai Healthcare City",
    "country": "UNITED ARAB EMIRATES",
    "from_vault": "FNB-NOSTRO-AT-INVESTEC-50023258486",
    "from_account": "50023258486",
    "sender_bic": "KORENETHAXXX",
    "ordering_bic": "IVESZAJJXXX",
    "network": "SWIFT MT103 dispatch (KoreNet hand-off)",
    "settlement": "T+0 (rail target — not yet bank-confirmed)",
    "correspondent": "FIRNZAJJXXX",
    "settled_at": body["receivedAt"],
    "exec_time_label": "Dispatched",
    "posted_at": "PENDING — internal posting not yet recorded",
    "gl_posted_note": "— glPosted NOT YET (dispatch only)",
    "status_summary": "DISPATCHED — hand-off accepted, bank credit pending",
    "apo_state": "PENDING (no internal posting recorded)",
    "slip_status": "DISPATCHED — hand-off recorded; settlement NOT confirmed",
    "sender_ledger_status": "DISPATCH RECORDED — internal GL posting pending",
    "receiver_ledger_status": "PENDING — no credit evidence",
    "value_date": "2026-10-21",
    "bank_contact": "Emirates Islamic Bank PJSC, Head Office Building, Dubai "
                    "Healthcare City, Dubai, UAE — beneficiary Khadija Islam "
                    "Perfume Trading L.L.C, IBAN AE10 0340 0037 0850 1517 102 "
                    "(KYC/AML/sanctions CLEARED per beneficiary record)",
    "resync_label": "USD 477.8M DISPATCH — STEP LOG",
    "resync_steps": [
        ["mt103 dispatch POST /api/v1/swift/mt103/dispatch", "202", "—"],
        ["hand-off recorded", "DISPATCHED", body["requestId"][:13]],
        ["bank ack / credit evidence", "PENDING", "—"],
    ],
    "audit_rows": [
        ["2026-10-07", "Runbook RB-GLOBALPI-JPM-EIB-SWIFT-USD477777777-001 "
                       "registered ACTIVE — instruction GLOBALPI-OUT-20261007-006 "
                       "(pinned JPM source, UETR b00e2331-…)"],
        ["2026-10-09", "Beneficiary legal name confirmed against bank-issued CIS "
                       "account-details sheet"],
        ["2026-10-21", "Owner directive: send from FNB nostro held at Investec "
                       "(50023258486), out via FNB (FIRNZAJJXXX) to Emirates "
                       "Islamic — supersedes the runbook's JPM source"],
        ["2026-10-21T12:22Z", "MT103 built, LICK-signed, POSTed to "
                             "/api/v1/swift/mt103/dispatch — fresh UETR "
                             f"{UETR}"],
        ["2026-10-21T12:22Z", f"HTTP 202 — DISPATCHED, requestId "
                             f"{body['requestId']}"],
        ["PENDING", "ACK_BENEFICIARY_CREDITED — awaiting bank-side credit "
                    "evidence"],
    ],
    "preack_status": "RECORDED — KoreNet API hand-off acknowledged (HTTP 202)",
    "ack_status": "PENDING — awaiting beneficiary bank credit evidence",
    "anchor_rows": [
        ["Dispatch requestId:", body["requestId"]],
        ["Hand-off:", f"{body['handOff']} ({body['variant']})"],
        ["Related ref:", receipt["related_reference"] + " (JPM runbook, "
          "superseded by this dispatch)"],
        ["Funding:", "FNB nostro at Investec 50023258486 -> FIRNZAJJXXX"],
    ],
    "ledger_sync_note": "Dispatch hand-off recorded at API boundary; "
                        "internal ledger posting pending",
    "ledger_merge_note": "Pending — no merge evidence for this dispatch",
    "gpi_status": "DISPATCHED — hand-off accepted; bank ack pending",
    "black_before": before,
    "black_during": during,
    "black_after": after,
    "mt103_raw": mt103_raw,
}

meta = {
    "purpose": "USD 477,777,777.77 T+0 target to Khadija Islam Perfume Trading "
               "L.L.C, Emirates Islamic Bank — FNB nostro at Investec via FNB",
    "state": "DISPATCHED = hand-off boundary acceptance. Not settlement; not "
            "beneficiary credit. Bank evidence pending.",
    "generated_by": "deliverables/mt799-format-test-20261021/"
                    "generate_paypack_477m_khadija.py",
}

if __name__ == "__main__":
    os.chdir(REPO)
    tmpl.render_paypack777([payment], OUT_DIR, meta)
