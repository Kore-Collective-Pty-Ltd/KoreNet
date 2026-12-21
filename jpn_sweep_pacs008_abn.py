import json, urllib.request, uuid

BASE = "http://localhost:8080"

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
    ("PACS-JPNMF100T-ABN-20261219", "4108061", "MARINE FOUNDATION"),
    ("PACS-JPNKT100T-ABN-20261219", "3004005003", "KUOCHI TSUDA"),
]

for msg_id, acct, name in payments:
    uetr = str(uuid.uuid4()).upper()
    e2e = f"JPN-SWEEP-{name.split()[0]}-100T-ABN-20261219"
    xml = pacs008(msg_id, uetr, "100000000000000", "EUR", acct, name, e2e)
    req = urllib.request.Request(
        BASE + "/api/payments/inbound/iso20022",
        data=xml.encode(),
        method="POST",
        headers={
            "Content-Type": "application/xml",
            "X-Message-Type": "pacs.008.001.08",
            "X-UETR": uetr,
            "X-Kore-Id": msg_id,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            print("===", name, "uetr", uetr)
            print("HTTP", r.status)
            print(r.read().decode()[:1200])
    except urllib.error.HTTPError as e:
        print("===", name, "HTTP", e.code, e.read().decode()[:800])
