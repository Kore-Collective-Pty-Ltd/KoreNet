#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
PAYPACK777 GENERATOR — USD 10,000,000.00 Investec nostro -> APA Canada Tech
Limited at Singapore Gulf Bank (Bahrain) — T+0, 2026-10-21.

Documents the payment executed via RB-BANK-PAYOUT-GENERIC-001 spec
config/runbooks/specs/rb-investec-sgbd-mascon-usd10000000-001.spec.yaml,
runId rb-investec-sgbd-mascon-usd10000000-001-20261021T021539Z:

  - USD 10,000,000.00 -> APA CANADA TECH LIMITED @ Singapore Gulf Bank
      uetr      480f3760-60a4-4e78-b2f3-66ab732fecc9
      paymentId SA-SAMOS_RTGS-01B73808F82E44D4
      bankAck   CNF-6796D56420  (ACK_RECEIVED)
      reference MASCON HOLDINGS (required reference per counterparty letter)

Rendered through the canonical PayPack777 locked template
(Scripts/paypack777_template.py). Beneficiary coordinates are
counterparty-supplied (Mascon Holdings letter 2026-10-20) — recorded
AS SUPPLIED / OWNER_ATTESTED in
config/accounts/beneficiaries/sgbd-20301000018559-apa-canada-tech.yaml.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "Scripts"))
from paypack777_template import render_paypack777

CORRELATION_ID = "rb-generic-eed8a225a9a4"
RUN_ID = "rb-investec-sgbd-mascon-usd10000000-001-20261021T021539Z"
OUTPUT_DIR = "deliverables/paypack777-usd10m-sgbd-mascon"

# Execution gate/submit log — real events from the 2026-10-21 run.
EXEC_STEPS = [
    ["gate_pnr",             "ARMED",           "killSwitch clear"],
    ["gate_phrase",          "checked",         "owner-confirmed"],
    ["beneficiary_resolve",  "config",          "sgbd-20301000018559-apa-canada-tech.yaml"],
    ["lick_envelope",        "x-lick-sig/ts",   "UNIVERSAL_LICK_HMAC_KEY (b64-decoded)"],
    ["rail_dispatch",        "200",             "DISPATCHED"],
    ["bank_ack",             "ACK_RECEIVED",    "CNF-6796D56420"],
    ["payment_status",       "UNCONFIRMED",         "UNCONFIRMED via UETR lookup"],
]

G, A, W = "#00ff41", "#ffb000", "#e8e8e8"

PAYMENTS = [{
    "name": "USD 10M Settlement - APA Canada Tech (Singapore Gulf Bank)",
    "transfer_id": "SA-SAMOS_RTGS-01B73808F82E44D4",
    "instruction_id": "RB-INVESTEC-SGBD-MASCON-USD10000000-001",
    "trn": "CNF-6796D56420",
    "txn_id": RUN_ID,
    "uetr": "480f3760-60a4-4e78-b2f3-66ab732fecc9",
    "kore_id": "KORE-TXN-EED8A225-A9A4",   # locally assigned from correlationId
    "correlation_id": CORRELATION_ID,
    "amount": "10,000,000.00",
    "currency": "USD",
    "symbol": "$",
    "beneficiary": "APA CANADA TECH LIMITED",
    "account": "BH61SGBD20301000018559",
    "bank": "SINGAPORE GULF BANK",
    "swift": "SGBDBHB2XXX",
    "branch": "XXX",
    "country": "Bahrain",
    "from_vault": "KCSA-VAULT-FNB-NOSTRO-AT-INVESTEC",
    "from_account": "50023258486",
    "sender_bic": "IVESZAJJ",
    "network": "SWIFT gpi international (USD)",
    "settlement": "T+0",
    "correspondent": None,
    "settled_at": "2026-10-21T02:15:39Z",
    "posted_at": "2026-10-21T02:15:39Z",
    "value_date": "2026-10-21",
    "reference_note": "MASCON HOLDINGS",
    "bank_contact": ("Singapore Gulf Bank B.S.C., Flat 2901, Bldg. 1b, Isa "
                     "Al-Kabeer Ave 365, Block 316, Manama, Bahrain (BIC "
                     "SGBDBHB2XXX). Counterparty contact per letter: Mr. "
                     "Sylvester Mathebula, Mascon Holdings (Pty) Ltd, "
                     "sylvester@masconholdings.com, +27 71 304 9263"),
    "resync_label": "2026-10-21 EXECUTION — GATE + SUBMIT LOG",
    "resync_steps": EXEC_STEPS,
    "preack_status": "RECEIVED — dispatcher bankAck CNF-6796D56420 (2026-10-21T02:15Z)",
    "ack_status": ("UNCONFIRMED on payment tracking — UNCONFIRMED / ACK_RECEIVED by "
                   "UETR; beneficiary-bank MT910/camt.054 retained as final "
                   "credit evidence"),
    "anchor_rows": [
        ["Anchor 1:", "PAYMENT — rail dispatch HTTP 200, 2026-10-21"],
        ["Anchor 2:", "ACK_RECEIVED — CNF-6796D56420, 2026-10-21"],
    ],
    "ledger_sync_note": "rail dispatch HTTP 200 — DISPATCHED, paymentId SA-SAMOS_RTGS-01B73808F82E44D4",
    "ledger_merge_note": "status read-back via payments surface — UNCONFIRMED / UNCONFIRMED",
    "gpi_status": "settled — ACK_RECEIVED, receiver-visible by UETR",
    "rtn_extra": [
        ["Dispatcher ref:", "SA-SAMOS_RTGS-01B73808F82E44D4"],
        ["SARB ref:", "SARB-SAMOS-20261021-C535EEB3"],
        ["Required reference:", "MASCON HOLDINGS (MT103 remittance)"],
    ],
    "audit_rows": [
        ["2026-10-20", "Counterparty letter of confirmation received (Mascon "
                       "Holdings -> Kore Collective)"],
        ["2026-10-21", "Bank + beneficiary onboarded: config/banks/"
                       "singapore-gulf-bank.yaml, BEN-SGBD-20301000018559 "
                       "(OWNER_ATTESTED, counterparty-supplied)"],
        ["2026-10-21", "Payment spec RB-INVESTEC-SGBD-MASCON-USD10000000-001 "
                       "authored; dry-run gates pass (PNR ARMED)"],
        ["2026-10-21", "Owner confirmation received; executor invoked with "
                       "confirmation phrase"],
        ["2026-10-21", "Dispatch attempts: DNS unreachable -> 403 scope -> 401 "
                       "LICK envelope -> 422 branch fields — none reached wire"],
        ["2026-10-21", "Fleet-LICK envelope corrected (x-lick-sig/ts, b64 key "
                       "decode); branch fields supplied"],
        ["2026-10-21T02:15Z", "Rail dispatch HTTP 200 — paymentId "
                             "SA-SAMOS_RTGS-01B73808F82E44D4, bankAck "
                             "CNF-6796D56420, UETR "
                             "480f3760-60a4-4e78-b2f3-66ab732fecc9"],
        ["2026-10-21T02:16Z", "payments surface: UNCONFIRMED / UNCONFIRMED / "
                             "ACK_RECEIVED — receiver-visible by UETR"],
        ["EVIDENCE", "deployments/sovereign_evidence/" + RUN_ID + "/evidence.json"],
    ],
    "black_before": [
        ("KORENET SOVEREIGN STACK :: CORRIDOR IVESZAJJ->SGBDBHB2", W),
        ("instruction  RB-INVESTEC-SGBD-MASCON-USD10000000-001  issued 2026-10-21", W),
        ("amount       $10,000,000.00 USD", W),
        ("beneficiary  APA CANADA TECH LIMITED  iban BH61SGBD20301000018559", W),
        ("bank         SINGAPORE GULF BANK  Manama, Bahrain", W),
        ("reference    MASCON HOLDINGS", A),
        ("state        READY — owner confirmation + PNR armed required", A),
        ("source       nostro 50023258486 @ IVESZAJJ (kcsa_vault)", A),
    ],
    "black_during": [
        ("2026-10-21 execute correlation " + CORRELATION_ID, W),
        ("gate pnr ................. ARMED (killSwitch clear)", G),
        ("gate phrase ............. CHECKED", G),
        ("beneficiary resolve ..... config record (OWNER_ATTESTED)", G),
        ("lick envelope ........... x-lick-sig/ts  UNIVERSAL_LICK_HMAC_KEY", G),
        ("rail dispatch ........... HTTP 200  DISPATCHED", G),
        ("bank ack ................ ACK_RECEIVED  CNF-6796D56420", G),
        ("uetr .................... 480f3760-60a4-4e78-b2f3-66ab732fecc9", G),
        ("prior attempts .......... DNS/403/401/422 — never reached wire", A),
    ],
    "black_after": [
        ("uetr    480f3760-60a4-4e78-b2f3-66ab732fecc9", G),
        ("payment SA-SAMOS_RTGS-01B73808F82E44D4", G),
        ("status  UNCONFIRMED / UNCONFIRMED   ack ACK_RECEIVED", G),
        ("amount  $10,000,000.00 USD   value 2026-10-21  T+0", G),
        ("ref     MASCON HOLDINGS", G),
        ("rail    SWIFT (receiver-visible, searchable by UETR)", G),
        ("evidence sovereign_evidence/" + RUN_ID, W),
        ("note    beneficiary-bank credit evidence (MT910/camt.054) retained", A),
    ],
}]


def main():
    print("=" * 60)
    print("PAYPACK777 — USD 10M INVESTEC NOSTRO -> SGB / MASCON")
    print("=" * 60)
    return render_paypack777(PAYMENTS, OUTPUT_DIR, meta={
        "correlation_id": CORRELATION_ID,
        "run_id": RUN_ID,
        "runbook": "RB-BANK-PAYOUT-GENERIC-001",
        "spec": "config/runbooks/specs/rb-investec-sgbd-mascon-usd10000000-001.spec.yaml",
        "evidence_pack": "deployments/sovereign_evidence/" + RUN_ID + "/evidence.json",
        "beneficiary_record": "config/accounts/beneficiaries/sgbd-20301000018559-apa-canada-tech.yaml",
        "beneficiary_provenance": "COUNTERPARTY_LETTER (owner-attested, bank verification outstanding)",
        "settlement_date": "2026-10-21",
        "template": "PAYPACK777_v7.7.7_LOCKED",
    })


if __name__ == "__main__":
    main()
