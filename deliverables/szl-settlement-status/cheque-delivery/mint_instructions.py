import os
import re

import pyodbc

LEGS = [
    dict(
        key="01a0fd77-21a7-7122-a3d8-50fafc2edff7",
        instr="INSTR-US-01a0fd77-21a7-7122-a3d8-50fafc2edff7",
        amount=2500000.00,
        currency="SZL",
        debtor_acct="KORE-VLT-4242141C-8008",
        debtor_bic="KORESZSZ",
        cred_acct="77402433728",
        cred_name="Mrs. Ndafudha F. Dlamini",
        cred_bic="SDSBSZMB",
        kore_id="DLAMINI-NF",
        uetr="de97ae67-8fd8-55a3-9344-978fbb8e0776",
        ext_ref="INSTR-ESW-113D8D247FA6",
        prov_ref="d8797bde-3d51-4f7d-9eab-43e762b91170",
    ),
    dict(
        key="01a0fd77-7b1d-7e5b-a7c5-98274157c9b6",
        instr="INSTR-US-01a0fd77-7b1d-7e5b-a7c5-98274157c9b6",
        amount=4500000.00,
        currency="SZL",
        debtor_acct="KORE-VLT-4242141C-8008",
        debtor_bic="KORESZSZ",
        cred_acct="77402012822",
        cred_name="SIBUKO ACRES (PTY) LTD",
        cred_bic="SDSBSZMB",
        kore_id="SIBUKO-ACRES",
        uetr="1ec87c6e-bb98-55ff-a71d-e79dca389fa3",
        ext_ref="INSTR-ESW-797A94675BF9",
        prov_ref="d8797bde-3d51-4f7d-9eab-43e762b91170",
    ),
]
_cs = os.environ["MSSQL_CONNECTION_STRING"]


def _get(k):
    m = re.search(k + r"=([^;]*)", _cs)
    return m.group(1) if m else ""


_uid = _get("User Id") or _get("UID")
_pwd = _get("Password") or _get("PWD")
_srv = _get("Server")
_db = _get("Database")
conn = pyodbc.connect(
    "DRIVER={ODBC Driver 18 for SQL Server};SERVER="
    + _srv
    + ";DATABASE="
    + _db
    + ";Authentication=ActiveDirectoryServicePrincipal;UID="
    + _uid
    + "@"
    + os.environ["AZURE_TENANT_ID"]
    + ";PWD="
    + _pwd
    + ";Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30",
    autocommit=False,
)
cur = conn.cursor()
for l in LEGS:
    cur.execute(
        "SELECT uetr FROM payments.payment_instructions WHERE idempotency_key=?",
        l["key"],
    )
    row = cur.fetchone()
    if row:
        print("REPLAY", l["kore_id"], "already minted, uetr=", row[0])
        continue
    cur.execute(
        """
INSERT INTO payments.payment_instructions
    (idempotency_key, instruction_type, status, tier, amount, currency,
     charge_bearer, debtor_account, debtor_bic, creditor_account, creditor_name, creditor_bic,
     clearing_rail, remittance_information, value_date, kore_id, uetr, correlation_id,
     external_reference, provider_reference, end_to_end_id, instruction_id,
     created_by, source_system)
VALUES
    (?, 'CREDIT_TRANSFER', 'DISPATCHED', 'UNCLASSIFIED', ?, ?,
     'SHA', ?, ?, ?, ?, ?,
     'NOMFC_POSTBOX', ?, CAST(GETUTCDATE() AS date), ?, ?, ?,
     ?, ?, ?, ?,
     'devin-agent:owner-instructed-us-replay', 'UNIVERSAL_SETTLEMENT')
""",
        l["key"],
        l["amount"],
        l["currency"],
        l["debtor_acct"],
        l["debtor_bic"],
        l["cred_acct"],
        l["cred_name"],
        l["cred_bic"],
        "US postbox replay of settlement " + l["key"],
        l["kore_id"],
        l["uetr"],
        l["key"],
        l["ext_ref"],
        l["prov_ref"],
        l["instr"],
        l["instr"],
    )
    print("MINTED", l["kore_id"], l["instr"], "uetr=", l["uetr"])
conn.commit()
for l in LEGS:
    cur.execute(
        "SELECT instruction_id,status,clearing_rail,uetr,amount,currency,creditor_bic,creditor_account FROM payments.payment_instructions WHERE idempotency_key=?",
        l["key"],
    )
    print(cur.fetchone())
conn.close()
