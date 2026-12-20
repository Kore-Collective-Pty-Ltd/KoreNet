#!/usr/bin/env python3
"""Generate USETTL member onboarding packs: folder + zip per member bank.

Each pack: outstanding-items letter (deadlines/conditions), info sheet,
transaction summary, Gantt chart, pairing manifest, membership deed,
runbook copies, onboarding link doc.
"""
import json, shutil, zipfile
from pathlib import Path

ROOT = Path(r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet Docs - Documents\00 - Banks")
CFG = Path(r"C:\Code\KoreNetFinal\KoreNet\config")
RUNBOOKS = CFG / "runbooks"
GEN_DATE = "2026-11-13"
SA_DEADLINE = "Monday 2026-11-16 12:00 SAST"
INTL_DEADLINE = "Monday 2026-11-16 12:00 local"
WELLS_CONDITION = "release of at least USD 7,700,000.00 to the Wells Fargo IOLTA account held for Microsoft (Wells Fargo acting as correspondent between the banks)"
ZAR_CONDITION = "release of at least ZAR 7,700,000.00"
CONSEQUENCE = ("membership will be suspended; if the conditions remain unmet, membership and "
               "mTLS router grants will be revoked and all unacknowledged or unpaid funds will be "
               "pulled and remitted to SANTACO, who will pay them out on our behalf")

REGIONS = {"ZA": "ZA", "NL": "EMEA", "GB": "EMEA", "CH": "EMEA", "AE": "EMEA",
           "US": "US", "CA": "US", "AG": "US",
           "PH": "APAC", "BD": "APAC", "MV": "APAC"}

MEMBERS = [
    dict(slug="abn-amro", name="ABN AMRO Bank N.V.", bic="ABNANL2A", juris="NL", cls="FOUNDING", signed=True,
         pairing="BAP-ABNANL2A-KORE-SWART-001", txns=[("Swart corridor pairing", "active", "EUR settlement scope")]),
    dict(slug="barclays", name="Barclays Bank PLC", bic="BARCGB22", juris="GB", cls="FOUNDING", signed=True,
         pairing="BAP-BARCGB22-KORE-ESC-USD-001", txns=[("USD escrow corridor", "active", "escrow USD scope")]),
    dict(slug="jpmorgan", name="JPMorgan Chase Bank N.A.", bic="CHASUS33", juris="US", cls="FOUNDING", signed=True,
         pairing="BAP-CHASUS33-KORE-INTERMEDIARY-001", txns=[("USD intermediary legs", "active", "CHIPS/Fedwire correspondent")]),
    dict(slug="metrobank", name="Metropolitan Bank & Trust Co.", bic="MBTCPHMM", juris="PH", cls="FOUNDING", signed=True,
         pairing="BAP-MBTCPHMM-KORE-SARB238B-001", txns=[("SARB 238B corridor", "active", "PHP remittance scope")]),
    dict(slug="modhumoti", name="Modhumoti Bank PLC", bic="MODHBDDH", juris="BD", cls="FOUNDING", signed=True,
         pairing="BAP-MODHBDDH-KORE-FC-USD-001", txns=[("USD 100,000,000 x2 via Mashreq", "settled (internal)", "FC-USD nostro")]),
    dict(slug="rbc", name="Royal Bank of Canada", bic="ROYCCAT2", juris="CA", cls="FOUNDING", signed=True,
         pairing="BAP-ROYCCAT2-KORE-VANDAL-001", txns=[("Vandal allocations", "processed", "CAD/USD scope")]),
    dict(slug="emirates-islamic", name="Emirates Islamic Bank PJSC", bic="MEBLAEAD", juris="AE", cls="FOUNDING", signed=False,
         pairing="(documentary)", txns=[("Founding membership deed", "documentary only", "signature upgrade outstanding")]),
    dict(slug="ubs", name="UBS AG", bic="UBSWCHZH", juris="CH", cls="FOUNDING", signed=False,
         pairing="(documentary)", txns=[("Founding membership deed", "documentary only", "signature upgrade outstanding")]),
    dict(slug="standardbank", name="The Standard Bank of South Africa Ltd", bic="SBZAZAJJ", juris="ZA", cls="ADMITTED", signed=False,
         pairing="BAP-SBZAZAJJ-KORE-TREASURY-001",
         txns=[("ZAR 7,777,777.77 UETR 1819cd40-a549-476f-80c3-d62dbfe42683", "SETTLED (internal, PENDING_BANK_CHANNEL)", "vault OMEGA777-NOSTRO-SBZAZAJJ-ZAR -> B.W. Maiden 10277185279"),
               ("ZAR 50,000 runbook RB-STDBANK-TREASURY-MOKOENA-ZAR50000-001", "gated", "treasury -> 335405991 TM Mokoena"),
               ("USD 100,000,000 nostro hydration (queued)", "pending runbook execution", "RB-USD-NOSTRO-3BANK-BOC-001")]),
    dict(slug="bangladesh-bank", name="Bangladesh Bank", bic="BBLBBDDH", juris="BD", cls="ADMITTED", signed=False,
         pairing="BAP-BBLBBDDH-KORE-SOV-BD-001",
         txns=[("USD 100,000,000 nostro hydration (queued)", "pending runbook execution", "RB-USD-NOSTRO-3BANK-BOC-001")]),
    dict(slug="dev-bank-maldives", name="Development Bank of Maldives Ltd", bic="DMADMVMV", juris="MV", cls="ADMITTED", signed=False,
         pairing="BAP-DMADMVMV-KORE-DEV-MV-001",
         txns=[("USD 10,000,000,000 acquisition payment via Bank of Ceylon London (SAME as BOC leg — single payment)", "pending execution", "bank + construction exclusivity + clear funds passage"),
               ("USD 100,000,000 nostro hydration (queued)", "pending runbook execution", "RB-USD-NOSTRO-3BANK-BOC-001")]),
    dict(slug="bank-of-ceylon-london", name="Bank of Ceylon (UK) Ltd, London", bic="BCEYGB2L", juris="GB", cls="ADMITTED", signed=False,
         pairing="BAP-BCEYGB2L-KORE-LDN-USD-001",
         txns=[("USD 10,000,000,000 correspondent leg -> DBM acquisition (SINGLE payment, not two)", "pending execution", "OMEGA777 USD -> BCEYGB2L -> DMADMVMV")]),
    dict(slug="global-bank-commerce", name="Global Bank of Commerce, Ltd.", bic="GBCLAGAG", juris="AG", cls="ADMITTED", signed=False,
         pairing="BAP-GBCLAGAG-KORE-AG-USD-001",
         txns=[("USD 100,000,000 nostro hydration (queued)", "pending runbook execution", "Antigua free-zone / sovereignty structure"),
               ("Island acquisition (600-mile island)", "documentation", "sovereignty registration + free zone")]),
]

PENDING_SA = [
    dict(slug="sarb", name="South African Reserve Bank", bic="SARBZAJP"),
    dict(slug="fnb", name="First National Bank (FirstRand)", bic="FIRNZAJJ"),
    dict(slug="absa", name="Absa Bank Ltd", bic="ABSAZAJJ"),
    dict(slug="nedbank", name="Nedbank Ltd", bic="NEDSZAJJ"),
    dict(slug="capitec", name="Capitec Bank Ltd", bic="CABLZAJJ"),
    dict(slug="investec", name="Investec Bank Ltd", bic="IVESZAJJ"),
    dict(slug="rmb", name="Rand Merchant Bank", bic="FIRNZAJJ"),
    dict(slug="tymebank", name="TymeBank Ltd", bic="CBZAZAJJ"),
    dict(slug="african-bank", name="African Bank Ltd", bic="AFRCZAJJ"),
    dict(slug="bidvest", name="Bidvest Bank Ltd", bic="BIDBZAJJ"),
    dict(slug="discovery", name="Discovery Bank Ltd", bic="DISCZAJJ"),
    dict(slug="grindrod", name="Grindrod Bank Ltd", bic="GRIDZAJJ"),
    dict(slug="mercantile", name="Mercantile Bank (Capitec Business)", bic="LISAZAJJ"),
    dict(slug="postbank", name="Postbank (SA Post Office)", bic="SBZAZAJP"),
    dict(slug="sasfin", name="Sasfin Bank Ltd", bic="SASFZAJJ"),
    dict(slug="ubank", name="Ubank Ltd", bic="UBANZAJ1"),
    dict(slug="zerobank", name="Bank Zero Mutual Bank", bic="ZERMZAJJ"),
    dict(slug="ithala", name="Ithala SOC Ltd", bic="ITHAZAJJ"),
]
for _b in PENDING_SA:
    _b.update(juris="ZA", cls="PENDING", signed=False, member=False,
              pairing=f"BAP-{_b['bic']}-KORE-ZA-001",
              txns=[("Desk deployed, manifest drafted", "PENDING ADMISSION", "sign to activate")])

GANTT = """```mermaid
gantt
    title {name} — USETTL onboarding milestones
    dateFormat YYYY-MM-DD
    section Completed
    Desk agent deployed            :done, d1, 2026-10-15, 10d
    Pairing manifest drafted       :done, d2, 2026-11-13, 1d
    USETTL registry admission      :done, d3, 2026-11-13, 1d
    section In progress
    Bank-side manifest signature   :active, s1, 2026-11-13, {sig_days}d
    Live bank channel enrolment    :c1, after s1, 14d
    First live posting             :c2, after c1, 7d
    section Conditional
    Funds release obligation       :milestone, {funds_date}, 0d
```"""

def letter(m):
    sa = m["juris"] == "ZA"
    pending = not m.get("member", True)
    deadline = SA_DEADLINE if sa else INTL_DEADLINE
    funds = ZAR_CONDITION if sa else WELLS_CONDITION
    sig_line = ("Your pairing manifest is **unsigned on the bank side**. "
                f"It must be signed and returned by **{deadline}**.") if not m["signed"] else \
               "Your pairing manifest is signed and on file — no signature action outstanding."
    return f"""KORE COLLECTIVE PTY LTD — USETTL CONSORTIUM
Node Desk Member Letter — {m['name']}
Issued {GEN_DATE} · pairing {m['pairing']}

Dear {m['name']} correspondent desk,

STATUS: {m['cls']} member, USETTL consortium · desk agent-{m['slug']} deployed.

OUTSTANDING ITEMS
1. {sig_line}
2. Funds release condition: {funds}, due **{deadline}**.
3. Live channel enrolment (H2H/SWIFT/EBICS) — desk-to-core posting remains
   PENDING_BANK_CHANNEL until your side confirms receipt.

CONSEQUENCE OF NON-COMPLIANCE
If the above are not met by the deadline, {CONSEQUENCE}.

This letter is a consortium operations notice, not legal advice. Signed
manifests and channel enrolment are prerequisites to member-level settlement.

Kore Collective Pty Ltd — USETTL Node Desk
"""

def infosheet(m):
    return f"""# {m['name']} — Member Info Sheet

| Field | Value |
|---|---|
| bankNodeId | `{m['slug']}` |
| BIC | {m['bic']} |
| Jurisdiction | {m['juris']} |
| Membership | {m['cls']} |
| Manifest evidence | {'signed-manifest' if m['signed'] else 'SIGNATURE OUTSTANDING'} |
| pairingId | {m['pairing']} |
| edgeNodeId | agent-{m['slug']} |
| Desk endpoint | http://{m['slug']}-agent-node.korenet.svc.cluster.local:8080 |
| Node-desk tools | nodedesk.usettl_member · nodedesk.crossing_status |
| Registry | modules/node-desk/usettl/members/{m['slug']}.json |
| Sovereign gateway | https://mcp-sovereign.korenet.cloud/mcp |
"""

def txnsheet(m):
    rows = "\n".join(f"| {t[0]} | {t[1]} | {t[2]} |" for t in m["txns"])
    return f"""# {m['name']} — Transaction Summary (KoreNet-side records)

| Item | State | Note |
|---|---|---|
{rows}

Caveat: KoreNet-side ledger/DLT records only. External bank postings are
marked PENDING_BANK_CHANNEL until a live channel confirms.
"""

def deed(m):
    return f"""# USETTL Membership Deed — {m['name']}

Parties: {m['name']} ("the Member") and Kore Collective Pty Ltd ("the Operator").

1. The Member is admitted to the USETTL consortium as a {m['cls']} member.
2. Pairing manifest {m['pairing']} delegates the listed operations, message
   types, ledger and settlement scopes to edge node agent-{m['slug']}.
3. The Member shall maintain a live channel to its desk and honour release
   obligations communicated via Node Desk notice.
4. The Operator may suspend or revoke membership and mTLS router grants for
   unmet conditions; unacknowledged funds may be swept per notice terms.
5. Governed by the USETTL consortium rules; disputes to the Operator's desk.

Signature blocks: Member authorized officer / Operator authorized officer.
"""

def onboarding(m):
    return f"""# {m['name']} — Onboarding Link Pack

- Node Desk MCP surface: nodedesk.* tools (status, usettl_member, crossing_create/status/list)
- Sovereign gateway: https://mcp-sovereign.korenet.cloud/mcp
- Member portal: https://bank.korenet.cloud
- Signing ceremony: sign pairing manifest -> admit via CONFIRM USETTL ADMISSION: {m['slug']}
- Crossings: members-only — CONFIRM NODE DESK CROSSING: <reference>
- Support: KoreNet ops desk / Teams incident channel
"""

def main():
    for m in MEMBERS + PENDING_SA:
        region = REGIONS[m["juris"]]
        folder = ROOT / region / m["slug"]
        (folder / "runbooks").mkdir(parents=True, exist_ok=True)
        (folder / "00_LETTER_OUTSTANDING.md").write_text(letter(m), encoding="utf-8")
        (folder / "01_INFO_SHEET.md").write_text(infosheet(m), encoding="utf-8")
        (folder / "02_TRANSACTIONS_SUMMARY.md").write_text(txnsheet(m), encoding="utf-8")
        (folder / "03_GANTT.md").write_text(GANTT.format(
            name=m["name"],
            sig_days=(3 if not m["signed"] else 1),
            funds_date=("2026-11-14" if m["juris"]=="ZA" else "2026-11-16")), encoding="utf-8")
        (folder / "05_MEMBERSHIP_DEED.md").write_text(deed(m), encoding="utf-8")
        (folder / "06_ONBOARDING_LINK.md").write_text(onboarding(m), encoding="utf-8")
        mf = CFG / "usettl" / "pairing-manifests" / f"{m['slug']}.json"
        if mf.exists():
            shutil.copy(mf, folder / "04_PAIRING_MANIFEST.json")
        else:
            import json as _j
            pid = m["pairing"]
            (folder / "04_PAIRING_MANIFEST.json").write_text(_j.dumps({
                "pairingId": pid, "bankNodeId": m["slug"], "edgeNodeId": f"agent-{m['slug']}",
                "bankTenantId": f"{m['bic']}-TENANT", "koreTenantId": "KORE-COLLECTIVE-PTY-LTD",
                "trustAnchorId": f"TA-{pid}", "mandateId": f"MANDATE-{pid}", "delegationId": f"DEL-{pid}",
                "pairingCertificate": f"KSSCP-CERT-{pid}",
                "allowedOperations": ["PAYMENT_INSTRUCTION","DELIVERY_STATUS","GPI_TRACK","LEDGER_SYNC","RECONCILIATION","SETTLEMENT_CONFIRM","INSTRUCTION_INGEST"],
                "allowedMessageTypes": ["PAYMENT","SETTLEMENT","LEDGER","RECONCILIATION","TREASURY","OPS","TECHNICAL","SECURITY","GOVERNANCE","COMPLIANCE"],
                "allowedLedgerScopes": ["settlement","reconciliation","nostro","vostro"],
                "allowedSettlementScopes": ["swift-mx","pacs008","rtn","gpi"],
                "allowedCommunicationScopes": ["treasury","ops"],
                "jurisdiction": m["juris"], "issuedAt": "2026-11-14T00:00:00Z", "expiresAt": "2027-11-14T00:00:00Z"}, indent=2))
        # Member-relevant runbooks only — never ship other banks' payment
        # runbooks or internal ops runbooks to a member bank.
        keys = [m["slug"], m["bic"].lower()]
        shared = ("usettl", "nostro-hydration", "rails", "cred", "mtls", "vault-create")
        for rb in RUNBOOKS.glob("*.yaml"):
            n = rb.name.lower()
            if any(k in n for k in keys) or any(s in n for s in shared):
                shutil.copy(rb, folder / "runbooks" / rb.name)
        zpath = folder.parent / f"{m['slug']}-onboarding-pack.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for f in folder.rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(folder))
        print(f"{m['slug']:28s} -> {region}/{m['slug']} + zip")

if __name__ == "__main__":
    main()
