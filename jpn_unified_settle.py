import json, urllib.request, uuid, sys

BASE = "http://korenet-api.korenet.svc.cluster.local:8080/api/unified-settlement"
ACTOR = "BENJII_PRIME"

def pacs008(msg_id, uetr, amount, ccy, cdtr_acct, cdtr_name, e2e):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{msg_id}</MsgId>
      <CreDtTm>2026-12-19T16:30:00Z</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{msg_id}</InstrId>
        <EndToEndId>{e2e}</EndToEndId>
        <UETR>{uetr}</UETR>
      </PmtId>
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
    {
        "payment_id": "INTL-ABNA-0C1C0ECF67EF4BCB",
        "msg_id": "PACS-JPNMF100T-ABN-20261219",
        "uetr": "2E5A4E37-4B5F-4F3F-8E44-D280BB1C36B0",
        "acct": "4108061", "name": "MARINE FOUNDATION",
        "e2e": "JPN-SWEEP-MARINE-100T-ABN-20261219",
    },
    {
        "payment_id": "INTL-ABNA-C1209C5D9B8E4F2B",
        "msg_id": "PACS-JPNKT100T-ABN-20261219",
        "uetr": "D4269447-3CDA-40C3-9B71-67B05E5A53D8",
        "acct": "3004005003", "name": "KUOCHI TSUDA",
        "e2e": "JPN-SWEEP-KUOCHI-100T-ABN-20261219",
    },
]

def call(method, path, body=None, actor=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
        headers={"Content-Type": "application/json", "X-Kore-Actor": actor or ""})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:600]

for p in payments:
    pid = p["payment_id"]
    xml = pacs008(p["msg_id"], p["uetr"], "100000000000000", "EUR", p["acct"], p["name"], p["e2e"])
    print("="*20, pid, p["name"])
    steps = [
        ("POST", "/ingest", {"origin": "ISO20022", "payload": xml, "payment_id": pid, "uetr": p["uetr"], "end_to_end_id": p["e2e"]}),
        ("POST", f"/{pid}/verify-beneficiary", {}),
        ("POST", f"/{pid}/approve-compliance", {}),
        ("POST", f"/{pid}/select-route", {}),
        ("POST", f"/{pid}/authorize", {"maker": "DEVIN_AGENT", "checker": "BENJII_PRIME"}),
        ("POST", f"/{pid}/submit", {"actor": ACTOR}),
        ("POST", f"/{pid}/external-settlement", {}),
        ("POST", f"/{pid}/reconcile", {}),
    ]
    for method, path, body in steps:
        code, resp = call(method, path, body, actor=ACTOR)
        print(f"{path} -> {code}")
        print(json.dumps(resp)[:800] if not isinstance(resp,str) else resp[:800])
