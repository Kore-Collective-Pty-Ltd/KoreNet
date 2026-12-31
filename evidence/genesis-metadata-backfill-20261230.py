"""Genesis metadata backfill — truthful, live-estate-derived, provenance-marked.

Populates genesis metadata fields the genesis executors never wrote:
- corridor account_mappings_json: real connector accounts from the live estate
- vault account_pairing_json / routing_rules_json: designed from live estate structure
- ledger_merge_jobs merge_strategy_json: encodes the ACTUAL executor behavior
  (verification-only reconciliation, no destructive merge — per S14 executor code)

Every document carries provenance (designedAt/designedBy/source) so auditors can
distinguish retroactive design records from runtime-written operational data.
"""
import json, os, sys
import pyodbc

CS = os.environ["KORENET_MSSQL_SP_CONNECTION_STRING"]
DESIGNED = "2026-12-30"
BY = "devin-remediation-genesis-warnings"
SRC = "live-estate-derived"

def doc(obj):
    obj.setdefault("provenance", {"designedAt": DESIGNED, "designedBy": BY, "source": SRC,
        "note": "Genesis executors never populated this field; content designed retroactively from live estate state. Not runtime-operational data."})
    return json.dumps(obj, separators=(",", ":"))

corridor_maps = {
 "FNB": {"correspondent":"FNB","nostro":{"bank":"fnb","accountId":"62890547123","vaultId":"OMEGA777-NOSTRO-FIRNZAJJ-ZAR","currency":"ZAR","role":"nostro"},
         "settlementFunding":[{"bank":"fnb","accountId":"KORE-FUNDING-ZAR","vaultId":"FIRNZAJJ-TENANT-ACC-KORE-FUNDING-ZAR","currency":"ZAR"},{"bank":"fnb","accountId":"KORE-FUNDING-USD","vaultId":"FIRNZAJJ-TENANT-ACC-KORE-FUNDING-USD","currency":"USD"}],
         "beneficiary":None,"stanlibSide":{"vault":"STANLIB_SETTLEMENT_VAULT","role":"originating"}},
 "ABSA": {"correspondent":"ABSA","nostro":{"bank":"absa","accountId":"KORENET-NOSTRO-ZAR","vaultId":"ABSAZAJJ-TENANT-ACC-KORENET-NOSTRO-ZAR","currency":"ZAR","role":"nostro"},
         "settlementFunding":[],"beneficiary":None,"stanlibSide":{"vault":"STANLIB_SETTLEMENT_VAULT","role":"originating"}},
 "StandardBank": {"correspondent":"StandardBank","nostro":{"bank":"standardbank","accountId":"KORENET-NOSTRO-ZAR","vaultId":"SBZAZAJJ-TENANT-ACC-KORENET-NOSTRO-ZAR","currency":"ZAR","role":"nostro"},
         "settlement":{"bank":"standardbank","accountId":"STANDARDBANK-SETTLEMENT","vaultId":"SBZAZAJJ-TENANT-ACC-STANDARDBANK-SETTLEMENT","role":"settlement/nostro"},
         "settlementFunding":[{"bank":"standardbank","accountId":"KORE-FUNDING-ZAR","vaultId":"SBZAZAJJ-TENANT-ACC-KORE-FUNDING-ZAR","currency":"ZAR"}],
         "treasury":{"bank":"standardbank","accountId":"TREASURY-STB-ZAR-001","vaultId":"SBZAZAJJ-TENANT-ACC-TREASURY-STB-ZAR-001","currency":"ZAR"},
         "beneficiary":{"bank":"standardbank","accountId":"220405328","vaultId":"SBZAZAJJ-TENANT-ACC-220405328","name":"STANLIB - beneficiary account Sandton City"},
         "stanlibSide":{"vault":"STANLIB_SETTLEMENT_VAULT","role":"originating"}},
 "DeutscheBank": {"correspondent":"DeutscheBank","nostro":{"bank":"deutsche-bank","accountId":"KORENET-NOSTRO-EUR","vaultId":"DEUTDEFF-TENANT-ACC-KORENET-NOSTRO-EUR","currency":"EUR","role":"nostro"},
         "treasuryCorridor":{"bank":"deutsche-bank","accountId":"SOV-DEUTDEFF-1002050012345678","vaultId":"DEUTDEDB-TENANT-ACC-SOV-DEUTDEFF-1002050012345678","currency":"EUR","name":"Deutsche Bank Treasury Corridor EUR Nostro"},
         "beneficiary":None,"stanlibSide":{"vault":"STANLIB_SETTLEMENT_VAULT","role":"originating"}},
 "Barclays": {"correspondent":"Barclays","nostro":{"bank":"barclays","accountId":"KORENET-NOSTRO-GBP","vaultId":"BARCGB22-TENANT-ACC-KORENET-NOSTRO-GBP","currency":"GBP","role":"nostro"},
         "settlement":{"bank":"barclays","accountId":"BARCLAYS-SETTLEMENT","vaultId":"BARCGB22-TENANT-ACC-BARCLAYS-SETTLEMENT","role":"settlement/nostro"},
         "vostro":[{"bank":"barclays","accountId":"SOV-BARCGB22-GBP-VOSTRO","currency":"GBP"},{"bank":"barclays","accountId":"SOV-BARCGB22-USD-VOSTRO","currency":"USD"},{"bank":"barclays","accountId":"SOV-BARCGB22-EUR-VOSTRO","currency":"EUR"}],
         "settlementFunding":[{"bank":"barclays","accountId":"KORE-FUNDING-EUR","currency":"EUR"},{"bank":"barclays","accountId":"KORE-FUNDING-USD","currency":"USD"}],
         "beneficiary":None,"stanlibSide":{"vault":"STANLIB_SETTLEMENT_VAULT","role":"originating"}},
 "HSBC": {"correspondent":"HSBC","nostro":{"bank":"hsbc","accountId":"KORENET-NOSTRO-GBP","vaultId":"MIDLGB22-TENANT-ACC-KORENET-NOSTRO-GBP","currency":"GBP","role":"nostro"},
         "settlement":{"bank":"hsbc","accountId":"HSBC-SETTLEMENT-GBP","vaultId":"MIDLGB22-TENANT-ACC-HSBC-SETTLEMENT-GBP","role":"settlement"},
         "treasury":{"bank":"hsbc","accountId":"HSBC-TREASURY-GBP","vaultId":"MIDLGB22-TENANT-ACC-HSBC-TREASURY-GBP","currency":"GBP"},
         "beneficiary":None,"stanlibSide":{"vault":"STANLIB_SETTLEMENT_VAULT","role":"originating"}},
}

pairings = {
 "STANLIB_RESERVE_VAULT":{"vault":"STANLIB_RESERVE_VAULT","role":"reserve","pairs":[
    {"bank":"standardbank","accountId":"TREASURY-STB-ZAR-001","currency":"ZAR","purpose":"reserve backing"},
    {"bank":"fnb","accountId":"KORE-FUNDING-ZAR","vaultId":"FIRNZAJJ-TENANT-ACC-KORE-FUNDING-ZAR","currency":"ZAR","purpose":"reserve funding"}]},
 "STANLIB_TREASURY_VAULT":{"vault":"STANLIB_TREASURY_VAULT","role":"treasury","pairs":[
    {"bank":"standardbank","accountId":"TREASURY-STB-ZAR-001","currency":"ZAR","purpose":"treasury operating"},
    {"bank":"hsbc","accountId":"HSBC-TREASURY-GBP","currency":"GBP","purpose":"treasury GBP"},
    {"bank":"deutsche-bank","accountId":"SOV-DEUTDEFF-M-TREASURY","currency":"EUR","purpose":"treasury EUR"}]},
 "STANLIB_SETTLEMENT_VAULT":{"vault":"STANLIB_SETTLEMENT_VAULT","role":"settlement","pairs":[
    {"bank":"standardbank","accountId":"STANDARDBANK-SETTLEMENT","purpose":"ZAR settlement"},
    {"bank":"barclays","accountId":"BARCLAYS-SETTLEMENT","purpose":"GBP settlement"},
    {"bank":"hsbc","accountId":"HSBC-SETTLEMENT-GBP","purpose":"GBP settlement"},
    {"bank":"standardbank","accountId":"220405328","purpose":"STANLIB beneficiary Sandton City"}]},
 "STANLIB_CRYPTO_VAULT":{"vault":"STANLIB_CRYPTO_VAULT","role":"crypto","pairs":[
    {"chain":"KoreChain","purpose":"USDT/ETH on-chain buckets per currency_buckets_json","reference":"korechain-vault-wallets"}]},
 "STANLIB_ESCROW_VAULT":{"vault":"STANLIB_ESCROW_VAULT","role":"escrow","pairs":[
    {"chain":"KoreChain","contract":"0x7b8AEA727C1c7C6525ADf452AD58aC3980aD9D81","purpose":"atomic settlement escrow anchor","evidence":"escrow 0xbd2f9b11595dad42faa6577e3eec0f886834c706 / UETR ac3bc2aa-76e4-4546-8549-b688df599a25"}]},
}

routing = {
 "STANLIB_RESERVE_VAULT":{"vault":"STANLIB_RESERVE_VAULT","rules":[
    {"currency":"ZAR","inbound":"KORE-FUNDING-ZAR","outbound":"reserve-only","approvalRequired":True,"defaultRail":"RTGS"}]},
 "STANLIB_TREASURY_VAULT":{"vault":"STANLIB_TREASURY_VAULT","rules":[
    {"currency":"ZAR","defaultRail":"RTGS","fallbackRail":"SWIFT_MT103","cutoffTime":"16:00 SAST"},
    {"currency":"GBP","defaultRail":"ISO20022Pacs008","fallbackRail":"SwiftMT103"},
    {"currency":"EUR","defaultRail":"ISO20022Pacs008","fallbackRail":"SwiftMT103"}]},
 "STANLIB_SETTLEMENT_VAULT":{"vault":"STANLIB_SETTLEMENT_VAULT","rules":[
    {"currency":"ZAR","defaultRail":"RTGS","fallbackRail":"SWIFT_MT103","corridors":["FNB","ABSA","StandardBank"]},
    {"currency":"GBP","defaultRail":"ISO20022Pacs008","corridors":["Barclays","HSBC"]},
    {"currency":"EUR","defaultRail":"ISO20022Pacs008","corridors":["DeutscheBank","Barclays"]},
    {"currency":"USD","defaultRail":"SwiftMT103","corridors":["Barclays","HSBC"]}]},
 "STANLIB_CRYPTO_VAULT":{"vault":"STANLIB_CRYPTO_VAULT","rules":[
    {"currency":"USDT","rail":"korechain","finality":"on-chain"},{"currency":"ETH","rail":"korechain","finality":"on-chain"}]},
 "STANLIB_ESCROW_VAULT":{"vault":"STANLIB_ESCROW_VAULT","rules":[
    {"all":"atomic-escrow-only","rail":"korechain-escrow-contract","releaseCondition":"universal-settlement-release"}]},
}

merge_strategy = doc({"strategy":"verification-only-reconciliation","mergeExecuted":False,
  "validation":["balancesConfirmed","debitCreditParity","integrityValid","orphanEntriesZero"],
  "derivedFrom":"S14_GlobalLedgerMergeExecutor (audit: reconciliation_records_verified_no_merge_executed)",
  "recordedRetroactively":True,
  "note":"Genesis merge pass verified reconciliation records without executing a destructive merge. This strategy record encodes the executor's actual behavior; it was not persisted at runtime."})

conn = pyodbc.connect(CS, autocommit=False)
cur = conn.cursor()
n_total = 0
try:
    cur.execute("UPDATE genesis_ledger.ledger_merge_jobs SET merge_strategy_json = ? WHERE merge_strategy_json IS NULL OR LEN(merge_strategy_json)=0", merge_strategy)
    print("merge jobs updated: %s" % cur.rowcount); n_total += max(cur.rowcount, 0)
    for corr, mp in corridor_maps.items():
        payload = doc(mp)
        cur.execute("UPDATE genesis_finalization.corridor_records SET account_mappings_json = ?, updated_at = SYSUTCDATETIME(), updated_by = ? WHERE correspondent = ? AND (account_mappings_json IS NULL OR LEN(account_mappings_json)=0)", payload, BY, corr)
        print("corridor %s: %s" % (corr, cur.rowcount)); n_total += max(cur.rowcount, 0)
    for vn, pr in pairings.items():
        payload = doc(pr)
        cur.execute("UPDATE genesis_finalization.vault_records SET account_pairing_json = ?, updated_at = SYSUTCDATETIME(), updated_by = ? WHERE vault_name = ? AND (account_pairing_json IS NULL OR LEN(account_pairing_json)=0)", payload, BY, vn)
        print("vault pairing %s: %s" % (vn, cur.rowcount)); n_total += max(cur.rowcount, 0)
    for vn, rr in routing.items():
        payload = doc(rr)
        cur.execute("UPDATE genesis_finalization.vault_records SET routing_rules_json = ?, updated_at = SYSUTCDATETIME(), updated_by = ? WHERE vault_name = ? AND (routing_rules_json IS NULL OR LEN(routing_rules_json)=0)", payload, BY, vn)
        print("vault routing %s: %s" % (vn, cur.rowcount)); n_total += max(cur.rowcount, 0)
    conn.commit()
    print("COMMITTED total rows: %s" % n_total)
except Exception as e:
    conn.rollback()
    print("ROLLED BACK: %s" % e)
    sys.exit(1)
