
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]
DSN = BASE + '/postgres?sslmode=require'

INTERESTING = [
    'public.TreasuryPaymentIntents', 'public.TreasuryApprovalRecords', 'public.TreasuryFedwireDetails',
    'public.TreasuryLiquidityCredits', 'public.TreasuryMarketOrders', 'public.TreasuryCryptoPurchaseAuditTrail',
    'public.TreasuryWhitelistedWallets', 'public.TreasuryCryptoPurchaseWithdrawals',
    'treasury_crypto.treasury_crypto_payment_intents', 'treasury_crypto.treasury_crypto_withdrawals',
    'treasury_crypto.treasury_crypto_audit_trail', 'treasury_crypto.treasury_crypto_market_orders',
    'treasury_crypto.treasury_crypto_state_transitions', 'treasury_crypto.treasury_crypto_liquidity_credits',
    'treasury.ledger_truth_event', 'treasury.shadow_ledger_mapping', 'treasury.treasury_override_posting',
    'public.ledger_entries', 'public.bond_records', 'public.vault_balances', 'public.credit_audit',
    'public.CardTransactions', 'public.CardRecords', 'public.StagedTransactions',
    'public.KoreTreasuries', 'public.Identities', 'public.ProductionUsers',
    'public.KoreNetworkCurrents', 'public.KoreNetworks', 'public.BankAccountPairings',
    'public.KoreCurrencies', 'public.KoreSequences', 'public.assets',
    'public.asset_monetisation_records', 'public.asset_tokenisation_records', 'public.asset_audit_log',
    'genesis_audit.genesis_audit_entries', 'genesis_core.genesis_runs',
    'genesis_finalization.account_records', 'genesis_finalization.institution_records',
    'genesis_finalization.vault_records', 'genesis_finalization.treasury_profiles',
    'genesis_ledger.vault_balance_entries', 'genesis_ledger.vault_balances',
    'ledger_finality.transactions', 'ledger_finality.posting_attestations',
    'ledger_finality.state_transitions', 'ledger_finality.replay_settlement_records',
    'ops.txn_state', 'ops.approval_request', 'ops.bank_profile',
    'settlement_authority.settlement_authority_ledger_exposures',
    'settlement_authority.settlement_authority_audit_hashes',
    'card_issuance.vault_instrument_bindings', 'card_issuance.card_issuance_audit_events',
    'card_issuance.issued_cards', 'dashboard.transaction_case', 'dashboard.escalation_event',
    'invariants.foundational_invariants', 'invariants.convergence_obligations',
    'teams.teams_audit_log',
]

async def main():
    conn = await asyncpg.connect(DSN)
    found = []
    for t in INTERESTING:
        schema, tbl = t.split('.', 1)
        try:
            n = await conn.fetchval(f'SELECT COUNT(*) FROM "{schema}"."{tbl}"')
            if n and n > 0:
                found.append((n, t))
                print(f'{n:6d}  {t}')
        except Exception as e:
            pass
    print(f'\nTotal: {len(found)} tables with data')
    await conn.close()

asyncio.run(main())
