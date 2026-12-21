import sys, os, uuid, json
sys.path.insert(0, '/app')
from config import load_config
import readiness as rm
from shadow_ledger import LedgerStore
from eventbus import EventPublisher

cfg = load_config()
store = LedgerStore()
try:
    pub = EventPublisher(cfg.service_bus_namespace, source='fnb-agent-node')
except Exception:
    pub = None
corr = str(uuid.uuid4())
report = rm.evaluate_readiness(cfg, publisher=pub, store=store, correlation_id=corr,
                               include_network=True, deep=True)
out = {'state': report.get('state'), 'productionReady': report.get('productionReady'),
       'node': getattr(cfg, 'agent_node_id', None), 'bank': getattr(cfg, 'bank_id', None),
       'blockingGaps': report.get('blockingGaps')}
if store.configured():
    store.record_readiness(node_id=cfg.agent_node_id, bank_id=cfg.bank_id,
                           environment=cfg.environment, state=report['state'],
                           checks=report['checks'], blocking_gaps=report['blockingGaps'],
                           correlation_id=corr)
    out['recorded'] = True
print('RESULT ' + json.dumps(out, default=str))
