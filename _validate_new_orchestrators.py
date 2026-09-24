"""Validate all 8 new orchestrators."""
import sys, os, json
sys.path.insert(0, r'c:\Code\KoreNet\KoreNet')
os.environ['LICK_HMAC_KEY'] = '6b6f72656e65745f736f7665726569676e5f6c69636b5f6b657932303235'

new_modules = [
    'korenet_infrastructure.sovereign.account_orchestration_orchestrator',
    'korenet_infrastructure.services.central_orchestration_orchestrator',
    'korenet_infrastructure.sovereign.lick_orchestration_orchestrator',
    'korenet_infrastructure.sovereign.lick_universal_orchestrator',
    'korenet_infrastructure.services.migration_orchestration_orchestrator',
    'korenet_infrastructure.services.mobile_orchestration_orchestrator',
    'korenet_infrastructure.sovereign.session_orchestrators',
    'korenet_infrastructure.services.treasury_transfer_orchestrator',
]

all_ok = True
for m in new_modules:
    short = m.split('.')[-1]
    try:
        mod = __import__(m, fromlist=['execute'])
        result = mod.execute(mode='RECONCILE')
        completed = result.get('phases_completed', result.get('status', '?'))
        failed = result.get('phases_failed', [])
        print(f'OK  {short}  completed={len(completed) if isinstance(completed, list) else completed}  failed={len(failed) if isinstance(failed, list) else failed}')
    except Exception as e:
        all_ok = False
        print(f'FAIL  {short}  ->  {type(e).__name__}: {e}')

print()
print('ALL PASS' if all_ok else 'FAILURES DETECTED')
