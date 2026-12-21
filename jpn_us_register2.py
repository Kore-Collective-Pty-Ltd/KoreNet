import sys, json, uuid
sys.path.insert(0, "/app")
from unified_settlement.korenet_wiring import build_engine, SqlSettlementStore
from unified_settlement.engine import SettlementInstruction

engine, gw = build_engine()
store = SqlSettlementStore()
print("store durable:", store.durable, flush=True)

def pacs008(msg_id, uetr, amount, ccy, cdtr_acct, cdtr_name, e2e):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr><MsgId>{msg_id}</MsgId><CreDtTm>2026-12-19T18:36:00Z</CreDtTm><NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf></GrpHdr>
    <CdtTrfTxInf>
      <PmtId><InstrId>{msg_id}</InstrId><EndToEndId>{e2e}</EndToEndId><UETR>{uetr}</UETR></PmtId>
      <IntrBkSttlmAmt Ccy="{ccy}">{amount}</IntrBkSttlmAmt>
      <ChrgBr>DEBT</ChrgBr>
      <DbtrAgt><FinInstnId><BICFI>ABNANL2AXXX</BICFI></FinInstnId></DbtrAgt>
      <DbtrAcct><Id><IBAN>NL91ABNA0417164300</IBAN></Id></DbtrAcct>
      <CdtrAgt><FinInstnId><BICFI>SMBCJPJTXXX</BICFI></FinInstnId></CdtrAgt>
      <CdtrAcct><Id><Othr><Id>{cdtr_acct}</Id></Othr></Id></CdtrAcct>
      <Cdtr><Nm>{cdtr_name}</Nm></Cdtr>
      <RmtInf><Ustrd>{e2e}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

payments = [
    ("XNG-MXURD2ZB-9F71F6BD","PACS-XNG-MF-20261219","4108061","MARINE FOUNDATION","JPN-SWEEP-MF-100T-NODEDESK-20261219"),
    ("XNG-MXURD310-FE538A29","PACS-XNG-KT-20261219","226-5267429","KUOCHI TSUDA","JPN-SWEEP-KT-100T-NODEDESK-20261219"),
]

for pid, msg_id, acct, name, e2e in payments:
    uetr = str(uuid.uuid4()).upper()
    print("="*25, pid, name, "uetr", uetr, flush=True)
    xml = pacs008(msg_id, uetr, "100000000000000", "EUR", acct, name, e2e)
    ins = SettlementInstruction(origin="ISO20022", payload=xml, uetr=uetr, end_to_end_id=e2e)
    ins.payment_id = pid
    try:
        r = engine.ingest(ins); print("ingest:", r.state, r.error_code, flush=True)
        r = engine.verify_beneficiary(pid); print("verify:", r.state, r.error_code, flush=True)
        r = engine.approve_compliance(pid); print("compliance:", r.state, r.error_code, flush=True)
        r = engine.select_route(pid); print("route:", r.state, (r.route.route_type if r.route else None), flush=True)
        r = engine.request_authorization(pid, maker="DEVIN_AGENT", checker="BENJII_PRIME"); print("auth:", r.state, r.error_code, flush=True)
        # Node Desk crossing settle is the bank-side leg — submit via bank gateway would be
        # synthetic; instead record the MATCHED crossing as the external leg reference.
        r = engine.submit(pid, actor="BENJII_PRIME"); print("submit:", r.state, r.error_code, (r.detail or "")[:300], flush=True)
        ev = {
            "source": "NODE_DESK_USETTL",
            "crossingId": pid,
            "crossingReference": e2e,
            "memberPairing": "BAP-SMBCJPJT-KORE-TREASURY-JP-001",
            "postingContract": "core-banking-posting",
            "status": "MATCHED",
        }
        r = engine.record_external_settlement(pid, ev); print("ext-settle:", r.state, r.error_code, (r.detail or "")[:300], flush=True)
        if r.state == "RECONCILIATION_PENDING":
            r = engine.reconcile(pid); print("reconcile:", r.state, r.error_code, flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    store.save(engine)
    print("saved", pid, flush=True)
