import sys, json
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
    <GrpHdr><MsgId>{msg_id}</MsgId><CreDtTm>2026-12-19T16:30:00Z</CreDtTm><NbOfTxs>1</NbOfTxs>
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
    ("INTL-ABNA-0C1C0ECF67EF4BCB","PACS-JPNMF100T-ABN-20261219","2E5A4E37-4B5F-4F3F-8E44-D280BB1C36B0","4108061","MARINE FOUNDATION","JPN-SWEEP-MARINE-100T-ABN-20261219"),
    ("INTL-ABNA-C1209C5D9B8E4F2B","PACS-JPNKT100T-ABN-20261219","D4269447-3CDA-40C3-9B71-67B05E5A53D8","3004005003","KUOCHI TSUDA","JPN-SWEEP-KUOCHI-100T-ABN-20261219"),
]

ACTOR = "BENJII_PRIME"
for pid, msg_id, uetr, acct, name, e2e in payments:
    print("="*25, pid, name, flush=True)
    xml = pacs008(msg_id, uetr, "100000000000000", "EUR", acct, name, e2e)
    ins = SettlementInstruction(origin="ISO20022", payload=xml, uetr=uetr, end_to_end_id=e2e)
    ins.payment_id = pid
    try:
        r = engine.ingest(ins)
        print("ingest:", r.state, r.error_code, flush=True)
        r = engine.verify_beneficiary(pid); print("verify:", r.state, r.error_code, flush=True)
        r = engine.approve_compliance(pid); print("compliance:", r.state, r.error_code, flush=True)
        r = engine.select_route(pid); print("route:", r.state, (r.route.route_type if r.route else None), flush=True)
        r = engine.request_authorization(pid, maker="DEVIN_AGENT", checker="BENJII_PRIME"); print("auth:", r.state, r.error_code, flush=True)
        r = engine.submit(pid, actor=ACTOR); print("submit:", r.state, r.error_code, r.detail[:300] if r.detail else "", flush=True)
        # external settlement evidence + reconcile
        ev = {}
        try:
            if gw is not None and hasattr(gw, "evidence_for"):
                ev = gw.evidence_for(pid) or {}
        except Exception as e:
            print("evidence_for err:", e, flush=True)
        r = engine.record_external_settlement(pid, ev); print("ext-settle:", r.state, r.error_code, (r.detail or "")[:300], flush=True)
        if r.state == "RECONCILIATION_PENDING":
            r = engine.reconcile(pid)
        print("reconcile:", r.state, r.error_code, flush=True)
    except Exception as e:
        import traceback; traceback.print_exc()
    store.save(engine)
    print("saved", pid, flush=True)
