import asyncio, logging, sys, os
sys.path.insert(0, '/app')
os.environ['KORENET_PG_CONNECTION_STRING'] = 'postgresql://bryanadmin:S!exy!@#12345@korenetprog.postgres.database.azure.com:5432/korenet_fabric?sslmode=require'
os.environ['LICK_HMAC_KEY'] = 'korenet-sovereign-lick-hmac-2026'
os.environ['KORENET_API_BASE_URL'] = 'http://korenet-api.default.svc.cluster.local:8080'
os.environ['ULL_ENDPOINT'] = 'http://ull.default.svc.cluster.local:80'
os.environ['SOVEREIGN_ORCHESTRATOR_CYCLE_S'] = '1'
logging.basicConfig(level=logging.WARNING, format='%(levelname)s %(message)s')

from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import SovereignStackUnifiedOrchestrator

async def run():
    orch = SovereignStackUnifiedOrchestrator()
    orch._running = True
    orch._cycle_count = 1
    tasks = [
        orch._cycle_migrations(),
        orch._cycle_topology(),
        orch._cycle_aiml(),
        orch._cycle_hydration(),
        orch._cycle_ledger_merge(),
        orch._cycle_uetr(),
        orch._cycle_uv_sync(),
        orch._cycle_rails(),
        orch._cycle_account_unification(),
        orch._cycle_settlement_finalisation(),
        orch._cycle_reconciliation(),
        orch._cycle_ledger_truth(),
        orch._cycle_instrument_validation(),
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    print('=== ORCHESTRATOR RESULTS ===')
    ok = 0
    for r in results:
        if isinstance(r, Exception):
            print(f'  ERROR: {str(r)[:80]}')
        else:
            status = r.status if hasattr(r,'status') else '?'
            domain = r.domain if hasattr(r,'domain') else '?'
            items = r.items_processed if hasattr(r,'items_processed') else 0
            errs = len(r.errors) if hasattr(r,'errors') else 0
            print(f'  {domain:30s} {status:10s} items={items} errors={errs}')
            if status in ('ok','OK'): ok += 1
    print(f'  TOTAL: {ok}/{len(results)} OK')

asyncio.run(run())
