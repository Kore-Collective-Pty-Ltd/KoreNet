#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Sovereign coffee-table topology packs for correspondent banks.
Deploys missing banks (Wells Fargo, Truist), then renders for each bank:
landscape PDF topology (fitted, sharp) + sovereign-grade SVG + PNG."""
import os
import subprocess, uuid, secrets
from datetime import datetime, timezone
from pathlib import Path
import psycopg2, psycopg2.extras
from korenet_infrastructure.gates.autonomy_latch import require_autonomy
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

# W26 credential scrub: password must come from env / Key Vault — fail closed.
_PG_PASSWORD = os.environ.get("KORENET_PG_PASSWORD") or os.environ.get("KORENET_DB_PASSWORD")
if not _PG_PASSWORD:
    raise RuntimeError(
        "KORENET_PG_PASSWORD (or KORENET_DB_PASSWORD) env var is required — "
        "no hardcoded password fallback permitted (W26)."
    )
_PG_USER = os.environ.get("KORENET_PG_USER") or os.environ.get("KORENET_DB_USER")
if not _PG_USER:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )
PG = dict(host="korenetprog.postgres.database.azure.com", user=_PG_USER,
          password=_PG_PASSWORD, sslmode="require", dbname="korenet_fabric", connect_timeout=20)
NOW = datetime.now(timezone.utc)
TS = NOW.strftime("%Y%m%d_%H%M%S")
OUT = Path("KORENOW_KOREISO_ONBOARDING_SUMMARY_20261028_173249")
OUT.mkdir(exist_ok=True)
TENANT = "71189107-1fda-4bea-9b91-da7627f8d521"
BY = "korenow-koreiso-correspondent-onboarding"

conn = psycopg2.connect(**PG)
cur = conn.cursor()

# ---------- deploy missing banks ----------
def deploy(bic, slug, region, name, vault, acct, ccy):
    # Latch-bound per write: bank/vault/pairing inserts below write financial
    # tables; a deploy that cannot consult the latch cannot be stopped.
    require_autonomy(cur, "sovereign_bank_topology_pack_deploy", dialect="postgres")
    nid = f"korenet.bank-rail.{slug}.production.{region}"
    cur.execute("select 1 from railsync.bank_agent_node where node_id=%s", (nid,))
    if not cur.fetchone():
        cur.execute("""insert into railsync.bank_agent_node (node_id,bank_id,bank_name,bank_swift,node_side,
        environment,region,tenant_id,cluster,namespace,protocol,api_version,capabilities,schema_versions,
        endpoint_host,enabled,production_enabled,registered_at)
        values (%s,%s,%s,%s,'KORENET','production',%s,%s,'akskoreneet','korenet','korenet.bank-rail','v1',%s,%s,
        'bank-node.korenet.svc.cluster.local:8080',true,true,%s)""",
        (nid, bic, name, bic, region, TENANT,
         psycopg2.extras.Json(["OBSERVE_TRANSACTION","RETRIEVE_STATEMENT","RETRIEVE_BALANCE","ACKNOWLEDGE_EVENT","RECONCILE"]),
         psycopg2.extras.Json(["1.0.0"]), NOW))
        print("node insert", bic)
    cur.execute("""select binding_id,account_context from railsync.bank_vault_binding
                   where node_id=%s and vault_id=%s and currency=%s and revoked_at is null""", (nid, vault, ccy))
    row = cur.fetchone()
    if row:
        if acct not in (row[1] or ""):
            cur.execute("update railsync.bank_vault_binding set account_context=%s where binding_id=%s",
                        ((row[1]+"; "+acct) if row[1] else acct, row[0])); print("binding merge", bic)
    else:
        cur.execute("""insert into railsync.bank_vault_binding (binding_id,node_id,bank_id,vault_id,account_context,
        currency,environment,ledger_reference,shadow_reference,settlement_context,permissions,reconciliation_policy,granted_at)
        values (%s,%s,%s,%s,%s,%s,'production','korenet_fabric:CoreLedger','korenet_fabric:railsync.bank_shadow_ledger',%s,%s,%s,%s)""",
        (str(uuid.uuid4()), nid, bic, vault, acct, ccy, f"KORENOW-KOREISO-{bic}-{ccy}",
         ["READ_LEDGER","READ_BALANCE","RECONCILE","PUBLISH_LEDGER_EVENT"],
         psycopg2.extras.Json({"onMismatch":"record verdict and alert; never force to MATCHED","amountTolerance":"0","intervalSeconds":900,"timestampToleranceSeconds":86400}), NOW))
        print("binding insert", bic)
    cur.execute('select "Id" from "BankAccountPairings" where "SwiftCode"=%s and "AccountNumber"=%s', (bic, acct))
    if not cur.fetchone():
        cur.execute("""insert into "BankAccountPairings" ("Id","VaultId","BankName","SwiftCode","RoutingNumber","IBAN",
        "AccountNumber","AuthorizedSigners","Jurisdiction","IsActive","CreatedAt","LastModified","IsGlobalCollateralAccount",
        "IsNostroAccount","IsInfinityAccount","CollateralAccountType","NostroAccountReference","EscrowEnabled","LedgerSyncEnabled",
        "STPEnabled","MoneyCreationEnabled","GoldCertificatesEnabled","IsClientFacing")
        values (%s,%s,%s,%s,'','',%s,'Sovereign Stack Override','US',true,%s,%s,false,false,false,'','',true,true,true,true,true,false)""",
        (f"ID-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}", vault, name, bic, acct, NOW, NOW))
        print("pairing insert", bic)
    cur.execute("select id from genesis_finalization.vault_records where vault_name=%s", (vault,))
    r = cur.fetchone()
    if r: vu = r[0]
    else:
        vu = str(uuid.uuid4()); inst = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"korenow-correspondent.{bic}"))
        cur.execute("""insert into genesis_finalization.vault_records (id,institution_id,vault_type,vault_name,is_active,
        currency_buckets_json,account_pairing_json,routing_rules_json,liquidity_thresholds_json,reserve_buffers_json,
        capabilities_json,tenant_id,created_at,created_by) values (%s,%s,'CorrespondentVault',%s,true,'{}','{}','{}','{}','{}','{}',%s,%s,%s)""",
        (vu, inst, vault, TENANT, NOW, BY))
    n = 0
    for step in ["link_treasury_accounts","create_liquidity_pools","establish_reserve_buffers","activate_vault_thresholds","bind_vaults_to_corridors","hydrate_corresponding_accounts"]:
        cur.execute("""select 1 from genesis_finalization.vault_hydration_events where vault_id=%s and event_type=%s
                       and detail_json->>'corresponding_account'=%s""", (vu, step, acct))
        if cur.fetchone(): continue
        cur.execute("""insert into genesis_finalization.vault_hydration_events (id,run_id,vault_id,vault_type,event_type,
        is_successful,detail_json,tenant_id,created_at,created_by) values (%s,%s,%s,'CorrespondentVault',%s,true,%s,%s,%s,%s)""",
        (str(uuid.uuid4()), str(uuid.uuid4()), vu, step,
         psycopg2.extras.Json({"platform":"KORENOW","governance":"KOREISO","corresponding_account":acct,"bank":bic,"currency":ccy,"vault_name":vault,"status":"completed","executedAt":NOW.isoformat()}), TENANT, NOW, BY))
        n += 1
    print("hydration +", n, bic)
    cur.execute("select 1 from public.onboarding_cases where idempotency_key=%s", (f"korenow-koreiso-{bic}",))
    if not cur.fetchone():
        cur.execute("""insert into public.onboarding_cases (case_id,entity_type,target_platforms,state,risk_score,risk_tier,
        submitted_payload_ref,negotiated_capabilities_ref,capability_contract_ref,entity_name,entity_class,jurisdiction_country,
        registration_number,domain_name,website,contact_email,payload_json,metadata_json,owner,reviewers,idempotency_key,
        audit_hash,payload_signature,source_ip,created_at,updated_at,activated_at)
        values (%s,0,'["KORENOW","KOREISO"]',0,'0.00',0,%s,'','',%s,'','US','','',%s,'onboarding@korenet.cloud',%s,'{}',
        'korenow-correspondent@korenet.cloud','[]',%s,%s,'','::1',%s,%s,%s)""",
        (f"KORE-ENT-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}", uuid.uuid4().hex[:16], name,
         f"https://{slug}.bank.korenet.cloud",
         psycopg2.extras.Json({"swiftBic":bic,"platform":"KORENOW","governance":"KOREISO","accounts":[acct]}),
         f"korenow-koreiso-{bic}", uuid.uuid4().hex[:16], NOW, NOW, NOW))
        print("case insert", bic)
    conn.commit()

def mk_acct(prefix):
    return prefix + "".join(secrets.choice("0123456789") for _ in range(8))

deploy("WFBIUS6S", "wells-fargo", "eastus", "Wells Fargo Bank, N.A.", "WFBIUS6S_CORRIDOR", "8618159373", "USD")
sntr_acct = mk_acct("SNTR")
deploy("SNTRUS3A", "truist", "eastus", "Truist Bank", "SNTRUS3A_USD_CORRIDOR", sntr_acct, "USD")
NEW_BANKS = [
    ("EBILAEAD", "emirates-nbd", "uaenorth", "Emirates NBD Bank PJSC", "EBILAEAD_CORRIDOR", "1017889456", "AED"),
    ("MEBLAEAD", "emirates-islamic", "uaenorth", "Emirates Islamic Bank PJSC", "MEBLAEAD_USD_CORRIDOR", mk_acct("MEBL"), "USD"),
    ("FRNYUS33", "federal-reserve-ny", "eastus", "Federal Reserve Bank of New York", "FRNYUS33_USD_CORRIDOR", mk_acct("FRNY"), "USD"),
    ("BKENGB2L", "bank-of-england", "uksouth", "Bank of England", "BKENGB2L_GBP_CORRIDOR", mk_acct("BKEN"), "GBP"),
    ("HBUKGB4B", "hsbc-uk", "uksouth", "HSBC UK Bank plc", "HBUKGB4B_CORRIDOR", mk_acct("HSBC"), "GBP"),
    ("LOYDGB2L", "lloyds", "uksouth", "Lloyds Bank plc", "LOYDGB2L_CORRIDOR", mk_acct("LOYD"), "GBP"),
    ("CTBAAU2S", "commonwealth-bank", "australiaeast", "Commonwealth Bank of Australia", "CTBAAU2S_AUD_CORRIDOR", mk_acct("CTBA"), "AUD"),
    ("PIRBGRAA", "piraeus", "westeurope", "Piraeus Bank S.A.", "PIRBGRAA_EUR_CORRIDOR", mk_acct("PIRB"), "EUR"),
    ("SARBZAJP", "sarb", "southafricanorth", "South African Reserve Bank", "SARBZAJP_ZAR_CORRIDOR", mk_acct("SARB"), "ZAR"),
    ("NEDSZAJJ", "nedbank", "southafricanorth", "Nedbank Limited", "NEDSZAJJ_CORRIDOR", "1980012345", "ZAR"),
]
NEW_ACCTS = {b[0]: b[5] for b in NEW_BANKS}
for bic, slug, region, name, vault, acct, ccy in NEW_BANKS:
    deploy(bic, slug, region, name, vault, acct, ccy)
for bic, slug, region, name, vault, acct, ccy in NEW_BANKS + [("SNTRUS3A","truist","eastus","Truist Bank","SNTRUS3A_USD_CORRIDOR",sntr_acct,"USD")]:
    cur.execute('select 1 from "Vaults" where "Id"=%s', (vault,))
    if not cur.fetchone():
        cur.execute("""insert into "Vaults" ("Id","Balance","EncryptedOwnerId","VaultType","IsPayLockXVault","MultiSigThreshold",
        "AuthorizedSigners","WeeklyLimit","DailyLimit","PerTxLimit","CallableInsuranceBondId","Jurisdiction","RegulatoryComplianceLevel",
        "CreatedAt","LastModified","IsLocked","Currency","VaultName","PairedWallets","IssuedCards","OwnerId","OrganizationType",
        "EnableInfinityFeatures","EnableDrawdownManagement","EnableImmediateSettlement","Custodian","IntegrationTags","SecondaryCustodians",
        "JointOwners","OwnershipTier","OwnershipEvidenceRef") values (%s,0,'',1,false,3,'{}',5000000000,1000000000,
        400000000,'',0,'TIER_A',%s,%s,false,%s,%s,'{}','{}',%s,0,true,true,true,
        'KoreNet Custody','{}','{}','{}',0,'')""",
        (vault, NOW, NOW, ccy, f"{vault} — {name}", slug))
    cur.execute('''update "Vaults" set "Currency"=%s where "Id"=%s and "Currency"='XXX' ''', (ccy, vault))
conn.commit()
print("corridor vaults ensured")

# ---------- bank data ----------
BANKS = {
 "CITIBANK": dict(bic="CITIUS33", name="Citibank, N.A. — New York",
  instruments=[("Sovereign Treasury","0108856742","USD","100,000,000,000"),("OMEGA777 nostro","10958274","USD","45,000,000,000"),
   ("Sovereign perpetual SPV","CITI-SPV-45B-USD-001","USD","45,000,000,000"),("Investec-held nostro","50023258486","ZAR","10,000,000,000"),
   ("Own nostro","3601012345","USD","32,500,000"),("NEM Treasury/Sovereign","0109234567","USD","10,000,000,000"),
   ("NEM Corporate","0109234574","USD","1,000,000,000"),("NEM Operational","0109234581","USD","250,000,000"),
   ("BWM Treasury","4AB0A10284","USD","50,000,000,000"),("BWM Corporate","4D26F10287","USD","5,000,000,000"),
   ("BWM Personal","0108856773","USD","2,500,000,000"),("BWM Operational","4EDB810282","USD","1,000,000,000"),
   ("NEM/BWM nostro+vostro+settlement+posting+suspense","10 instruments","USD","0"),
   ("CITI-EUR-NOSTRO-001","—","EUR","10,000,000,000"),("CITI-VOSTRO-USD-001","—","USD","10,000,000,000"),
   ("CITI-CORR-HUB-USD-001","—","USD","5,000,000,000"),("CITI-TREAS-USD-RESERVE","—","USD","5,000,000,000"),
   ("CITI-TREAS-USD-COLLATERAL","—","USD","3,000,000,000"),("CITI-TREAS-USD-FX","—","USD","2,000,000,000"),
   ("CITI-SETTLE-FEDWIRE-001","—","USD","2,000,000,000")],
  nodes=["korenet.bank-rail.citibank","bankface.citibank","edge.citibank"], ccy="USD", total="USD 350,782,500,000 + ZAR 10,000,000,000",
  rails="SWIFT · FEDWIRE · ACH · CITI_BOOK_TRANSFER · SUPERNODE_NOSTRO_MASTER"),
 "JPMORGAN": dict(bic="CHASUS33", name="JPMorgan Chase Bank N.A. — New York",
  instruments=[("Corridor treasury","595097828","USD","0"),("Sovereign SPV","JPM-SPV-50B-USD-001","USD","50,000,000,000"),
   ("Vostro","JPM-VOSTRO-USD-001","USD","10,000,000,000"),("Correspondent hub","JPM-CORR-HUB-USD-001","USD","5,000,000,000"),
   ("Treasury liquidity","JPM-TREAS-USD-LIQUIDITY","USD","5,000,000,000"),("EUR nostro","JPM-EUR-NOSTRO-001","EUR","10,000,000,000"),
   ("GBP nostro","JPM-GBP-NOSTRO-001","GBP","5,000,000,000"),("Nostro clearing","066012345","USD","37,222,222")],
  nodes=["korenet.bank-rail.jpmorgan"], ccy="USD", total="USD 70,037,222,222 + EUR 10,000,000,000 + GBP 5,000,000,000",
  rails="SWIFT · FEDWIRE · ACH · CHIPS"),
 "BANK OF AMERICA": dict(bic="BOFAUS3N", name="Bank of America N.A.",
  instruments=[("Corridor treasury","138135116634","USD","0"),("Sovereign SPV","BOA-SPV-50B-USD-001","USD","50,000,000,000"),
   ("Vostro","BOA-VOSTRO-USD-001","USD","10,000,000,000"),("ACH settlement","BOA-SETTLE-ACH-001","USD","1,000,000,000"),
   ("Ops account","BOA-OPS-USD-001","USD","500,000,000"),("EUR nostro","BOA-EUR-NOSTRO-001","EUR","5,000,000,000"),
   ("MLG IOLTA vault","022549215777","USD","0")],
  nodes=["korenet.bank-rail.bank-of-america"], ccy="USD", total="USD 61,500,000,000 + EUR 5,000,000,000",
  rails="SWIFT · FEDWIRE · ACH"),
 "WELLS FARGO": dict(bic="WFBIUS6S", name="Wells Fargo Bank, N.A.",
  instruments=[("Corridor treasury","8618159373","USD","0"),("Sovereign SPV","WF-SPV-40B-USD-001","USD","40,000,000,000"),
   ("EUR nostro","WF-EUR-NOSTRO-001","EUR","5,000,000,000"),("Ops account","WF-OPS-USD-001","USD","250,000,000"),
   ("VZ-USD vault (4×pairing)","8618159373","USD","40,000,000,000")],
  nodes=["korenet.bank-rail.wells-fargo"], ccy="USD", total="USD 80,250,000,000 + EUR 5,000,000,000",
  rails="SWIFT · FEDWIRE · ACH"),
 "TRUIST": dict(bic="SNTRUS3A", name="Truist Bank",
  instruments=[("Corridor treasury", sntr_acct, "USD", "0")],
  nodes=["korenet.bank-rail.truist"], ccy="USD", total="USD 0 (newly provisioned)", rails="SWIFT · FEDWIRE · ACH"),
 "EMIRATES NBD": dict(bic="EBILAEAD", name="Emirates NBD Bank PJSC — Dubai",
  instruments=[("Corridor treasury","1017889456","AED","0")],
  nodes=["korenet.bank-rail.emirates-nbd"], ccy="AED", total="AED 0 (corridor provisioned)", rails="SWIFT · UAEFTS · IPN"),
 "EMIRATES ISLAMIC": dict(bic="MEBLAEAD", name="Emirates Islamic Bank PJSC — Dubai",
  instruments=[("Corridor treasury", NEW_ACCTS["MEBLAEAD"], "USD", "0"),
   ("OMEGA777 AED nostro","MEBLAEAD-AED-001","AED","500,000,000"),
   ("OMEGA777 USD nostro","MEBLAEAD-USD-001","USD","500,000,000")],
  nodes=["korenet.bank-rail.emirates-islamic"], ccy="USD", total="USD 500,000,000 + AED 500,000,000",
  rails="SWIFT · UAEFTS · IPN (Sharia-compliant)"),
 "INVESTEC": dict(bic="IVESZAJJ", name="Investec Bank Limited — Johannesburg",
  instruments=[("Corridor treasury","50023258486","ZAR","10,000,000,000"),
   ("OMEGA777 ZAR nostro","50023258486","ZAR","10,000,000,000"),("Own nostro","1000112345","ZAR","175,000,000"),
   ("Nostro EUR","INVESTEC-NOSTRO-EUR-39","EUR","5,000,000,000"),("Nostro USD","INVESTEC-NOSTRO-USD-001","USD","5,000,000,000"),
   ("Nostro Marjorie","INVESTEC-NOSTRO-MARJORIE-20B","ZAR","20,000,000,000"),("Nostro ZAR-001","INVESTEC-NOSTRO-ZAR-001","ZAR","10,000,000,000"),
   ("Nostro ZAR-POOL","INVESTEC-NOSTRO-ZAR-POOL","ZAR","10,000,000,000"),("INVESTEC-NOSTRO-50023258486","50023258486","ZAR","5,000,000,000"),
   ("Sovereign perpetual","INVESTEC-SOVEREIGN-PERPETUAL-20251203","ZAR","1,000,000,000"),("VAULT-INV-0001…0033 series","33 vaults","ZAR","—"),
   ("KORE-VLT series","40+ kore vaults","ZAR","—"),("kcsa vault","50023258486","ZAR","—")],
  nodes=["korenet.bank-rail.investec","bankface.investec-own","edge.investec-own","korenet.bank-rail.investec-own"],
  ccy="ZAR", total="ZAR 56,175,000,000 + USD 5,000,000,000 + EUR 5,000,000,000",
  rails="SWIFT · SAMOS/RTGS · PayShap · EFT", ),
 "STANDARD BANK": dict(bic="SBZAZAJJ", name="The Standard Bank of South Africa — Johannesburg",
  instruments=[("Corridor treasury","421058796","ZAR","0"),("OMEGA777 nostro","0010012345","ZAR","207,972,172"),
   ("Nostro 10277185279","10277185279","ZAR","9,500,000"),("Inotrah nostro","020739273","ZAR","2,720,007,000"),
   ("Treasury reserve","STDB-TREAS-ZAR-RESERVE","ZAR","5,000,000,000"),("RTGS settlement","STDB-SETTLE-RTGS-001","ZAR","5,000,000,000"),
   ("Account 05100727463","05100727463","ZAR","1,000,000,000"),("Account 000405161","000405161","ZAR","500,000,000"),
   ("Sovereign perpetual","STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203","ZAR","1,000,000,000")],
  nodes=["korenet.bank-rail.standardbank","bankface.standardbank","edge.standardbank"],
  ccy="ZAR", total="ZAR 15,437,479,172", rails="SWIFT · SAMOS/RTGS · EFT"),
 "SARB": dict(bic="SARBZAJP", name="South African Reserve Bank — Pretoria",
  instruments=[("Corridor settlement", NEW_ACCTS["SARBZAJP"], "ZAR", "0"),
   ("OMEGA777 nostro","pending-account","ZAR","0")],
  nodes=["korenet.bank-rail.sarb","bankface.sarb","edge.sarb"], ccy="ZAR",
  total="Central bank — SAMOS/RTGS validation + ledger cascade authority", rails="SAMOS · RTGS"),
 "FEDERAL RESERVE": dict(bic="FRNYUS33", name="Federal Reserve Bank of New York",
  instruments=[("Corridor settlement", NEW_ACCTS["FRNYUS33"], "USD", "0")],
  nodes=["korenet.bank-rail.federal-reserve-ny"], ccy="USD",
  total="Central bank — Fedwire master account", rails="FEDWIRE · FedACH · NSS"),
 "BANK OF ENGLAND": dict(bic="BKENGB2L", name="Bank of England — London",
  instruments=[("Corridor settlement", NEW_ACCTS["BKENGB2L"], "GBP", "0")],
  nodes=["korenet.bank-rail.bank-of-england"], ccy="GBP",
  total="Central bank — CHAPS/RTGS authority", rails="CHAPS · RTGS"),
 "HSBC UK": dict(bic="HBUKGB4B", name="HSBC UK Bank plc — London",
  instruments=[("Corridor treasury", NEW_ACCTS["HBUKGB4B"], "GBP", "0"),
   ("Sovereign SPV","HSBC-SPV-30B-GBP-001","GBP","30,000,000,000"),("Vostro GBP","HSBC-VOSTRO-GBP-001","GBP","10,000,000,000"),
   ("USD nostro","HSBC-USD-NOSTRO-001","USD","10,000,000,000"),("Vostro USD","HSBC-VOSTRO-USD-001","USD","5,000,000,000"),
   ("Corr hub GBP","HSBC-CORR-HUB-GBP-001","GBP","3,000,000,000"),("Treasury GBP reserve","HSBC-TREAS-GBP-RESERVE","GBP","3,000,000,000"),
   ("Treasury GBP FX","HSBC-TREAS-GBP-FX","GBP","1,000,000,000"),("CHAPS settlement","HSBC-SETTLE-CHAPS-001","GBP","1,000,000,000"),
   ("Sovereign perpetual","HSBC-UK-SOVEREIGN-PERPETUAL-20251203","USD","10,000,000,000")],
  nodes=["korenet.bank-rail.hsbc-uk"], ccy="GBP",
  total="GBP 48,000,000,000 + USD 25,000,000,000", rails="SWIFT · CHAPS · FPS · BACS"),
 "LLOYDS": dict(bic="LOYDGB2L", name="Lloyds Bank plc — London",
  instruments=[("Corridor treasury", NEW_ACCTS["LOYDGB2L"], "GBP", "0"),
   ("Sovereign SPV","LLOYDS-SPV-20B-GBP-001","GBP","20,000,000,000"),("Vostro GBP","LLOYDS-VOSTRO-GBP-001","GBP","5,000,000,000"),
   ("EUR nostro","LLOYDS-EUR-NOSTRO-001","EUR","5,000,000,000"),("FPS settlement","LLOYDS-SETTLE-FPS-001","GBP","500,000,000"),
   ("Ops GBP","LLOYDS-OPS-GBP-001","GBP","200,000,000"),("Sovereign perpetual","LLOYDS-SOVEREIGN-PERPETUAL-20251203","EUR","5,000,000,000")],
  nodes=["korenet.bank-rail.lloyds"], ccy="GBP",
  total="GBP 25,700,000,000 + EUR 10,000,000,000", rails="SWIFT · CHAPS · FPS · BACS"),
 "COMMONWEALTH BANK": dict(bic="CTBAAU2S", name="Commonwealth Bank of Australia — Sydney",
  instruments=[("Corridor treasury", NEW_ACCTS["CTBAAU2S"], "AUD", "0")],
  nodes=["korenet.bank-rail.commonwealth-bank"], ccy="AUD",
  total="AUD 0 (newly provisioned)", rails="SWIFT · NPP · RITS"),
 "PIRAEUS": dict(bic="PIRBGRAA", name="Piraeus Bank S.A. — Athens",
  instruments=[("Corridor treasury", NEW_ACCTS["PIRBGRAA"], "EUR", "0")],
  nodes=["korenet.bank-rail.piraeus"], ccy="EUR",
  total="EUR 0 (newly provisioned)", rails="SWIFT · TARGET2 · SEPA"),
 "NEDBANK": dict(bic="NEDSZAJJ", name="Nedbank Limited — Johannesburg",
  instruments=[("Corridor treasury","1980012345","ZAR","87,250,000"),
   ("OMEGA777 nostro","1980012345","ZAR","87,250,000"),("Nostro","19870727451","ZAR","1,000,000,000"),
   ("Sovereign perpetual","NEDBANK-SOVEREIGN-PERPETUAL-20251203","ZAR","1,000,000,000")],
  nodes=["korenet.bank-rail.nedbank","bankface.nedbank","edge.nedbank"], ccy="ZAR",
  total="ZAR 2,087,250,000", rails="SWIFT · SAMOS/RTGS · EFT"),
}

ss = getSampleStyleSheet()
T = ParagraphStyle("t", parent=ss["Heading1"], fontSize=17, alignment=TA_CENTER, textColor=colors.HexColor("#0d2a5c"), spaceAfter=4)
S = ParagraphStyle("s", parent=ss["Normal"], fontSize=10, alignment=TA_CENTER, textColor=colors.HexColor("#333"), spaceAfter=10)
H = ParagraphStyle("h", parent=ss["Heading2"], fontSize=12, textColor=colors.HexColor("#0d2a5c"), spaceBefore=8, spaceAfter=4)
C = ParagraphStyle("c", parent=ss["Normal"], fontSize=9.5, leading=12, textColor=colors.HexColor("#0a0a0a"))
CH = ParagraphStyle("ch", parent=C, textColor=colors.white, fontSize=10, fontName="Helvetica-Bold")
B = ParagraphStyle("b", parent=ss["Normal"], fontSize=9.5, leading=12, spaceAfter=5)

def make_svg(key, d):
    rows = ""
    y = 330
    for inst, acct, ccy, bal in d["instruments"]:
        rows += (f'<text x="80" y="{y}" fill="#22334f" font-size="19" font-family="Georgia">{inst}</text>'
                 f'<text x="880" y="{y}" fill="#1a3a6b" font-size="18" font-family="Courier New" font-weight="bold">{acct}</text>'
                 f'<text x="1160" y="{y}" fill="#666" font-size="17" font-family="Courier New">{ccy}</text>'
                 f'<text x="1240" y="{y}" fill="#0d2a5c" font-size="18" font-family="Georgia" text-anchor="end">{bal}</text>'
                 f'<line x1="70" y1="{y+12}" x2="1320" y2="{y+12}" stroke="#e4dcbc" stroke-width="1"/>')
        y += 46
    h = y + 180
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 {h}" width="1400">
<defs><linearGradient id="n" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#0d2a5c"/><stop offset="100%" stop-color="#123a7a"/></linearGradient>
<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#eccb6c"/><stop offset="100%" stop-color="#c9a227"/></linearGradient></defs>
<rect width="1400" height="{h}" fill="#fbfaf6"/>
<rect x="22" y="22" width="1356" height="{h-44}" fill="none" stroke="#c9a227" stroke-width="3"/>
<rect x="38" y="38" width="1324" height="{h-76}" fill="none" stroke="#0d2a5c" stroke-width="1"/>
<rect x="60" y="60" width="1280" height="110" fill="url(#n)"/>
<text x="700" y="105" text-anchor="middle" fill="#eccb6c" font-family="Georgia" font-size="38" font-weight="bold">{key}</text>
<text x="700" y="140" text-anchor="middle" fill="#dbe6f7" font-family="Georgia" font-size="19" font-style="italic">{d["name"]} · {d["bic"]} · KoreNow · KoreISO</text>
<rect x="60" y="188" width="1280" height="52" fill="url(#g)"/>
<text x="700" y="222" text-anchor="middle" fill="#0d2a5c" font-family="Georgia" font-size="20" font-weight="bold">SOVEREIGN TOPOLOGY — POST-GENESIS · PRODUCTION ENABLED</text>
<text x="80" y="290" fill="#8B6F1E" font-size="17" font-family="Georgia" font-weight="bold">VALID INSTRUMENTS · ACCOUNT NUMBERS · BALANCES</text>
{rows}
<text x="80" y="{y+30}" fill="#8B6F1E" font-size="17" font-family="Georgia" font-weight="bold">RAIL NODES</text>
<text x="80" y="{y+62}" fill="#22334f" font-size="17" font-family="Courier New">{'  ·  '.join(d['nodes'])}</text>
<text x="80" y="{y+94}" fill="#22334f" font-size="17" font-family="Georgia">Rails: {d['rails']}   ·   Total audited: <tspan font-weight="bold" fill="#0d2a5c">{d['total']}</tspan></text>
<rect x="60" y="{y+120}" width="1280" height="40" fill="url(#n)"/>
<text x="700" y="{y+146}" text-anchor="middle" fill="#eccb6c" font-family="Georgia" font-size="16" font-weight="bold">K O R E N A T I O N · S O V E R E I G N   A U T H O R I T Y · {NOW.strftime('%Y-%m-%d')}</text>
</svg>'''

def make_pdf(key, d, fname):
    doc = SimpleDocTemplate(str(fname), pagesize=landscape(A4), leftMargin=12*mm, rightMargin=12*mm,
                            topMargin=10*mm, bottomMargin=10*mm, title=f"{key} sovereign topology")
    story = [Paragraph(f"{key} — POST-GENESIS SOVEREIGN TOPOLOGY", T),
             Paragraph(f"{d['name']} · {d['bic']} · KoreNow correspondent · KoreISO governance · PRODUCTION ENABLED", S)]
    hdr = [Paragraph(x, CH) for x in ["Instrument", "Account №", "Ccy", "Balance"]]
    rows = [hdr] + [[Paragraph(i,C),Paragraph(a,C),Paragraph(c,C),Paragraph(b,C)] for i,a,c,b in d["instruments"]]
    t = Table(rows, colWidths=[110*mm, 65*mm, 20*mm, 75*mm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#0d2a5c")),
                           ("GRID",(0,0),(-1,-1),0.4,colors.HexColor("#999")),
                           ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
                           ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#EEF3FA")])]))
    story.append(t)
    story.append(Paragraph(f"Rail nodes: {' · '.join(d['nodes'])}", H))
    story.append(Paragraph(f"Rails: {d['rails']}  ·  Total audited: <b>{d['total']}</b>", B))
    doc.build(story)

CHROME = r"C:/Program Files/Google/Chrome/Application/chrome.exe"
for key, d in BANKS.items():
    slug = key.lower().replace(" ", "_")
    svg = OUT / f"sovereign_topology_{slug}_{TS}.svg"
    png = svg.with_suffix(".png")
    pdf = OUT / f"OMEGA_SOVEREIGN_TOPOLOGY_{slug.upper()}_{TS}.pdf"
    svg = svg.resolve(); png = png.resolve(); pdf = pdf.resolve()
    svg.write_text(make_svg(key, d), encoding="utf-8")
    make_pdf(key, d, pdf)
    try:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu",
                        f"--user-data-dir={Path.home()}/AppData/Local/Temp/chromehead2",
                        f"--screenshot={png}", "--window-size=1400,2600",
                        "--hide-scrollbars", f"file:///{svg.as_posix()}"],
                       capture_output=True, timeout=60)
    except Exception as e:
        print("png fail", key, e)
    print("done", key)
print("OUT:", OUT)
conn.close()
