import json

MANIFEST = '_nostro_deploy_manifest_NOSTRO-DEPLOY-20260506021515-F46E4ADA.json'

with open(MANIFEST) as f:
    m = json.load(f)

accs = m['accounts']
rt = m['routing_table']

# --- Full account audit by category ---
cats_order = ['CORRESPONDENT','TREASURY_SUB','OPERATIONAL','SETTLEMENT',
              'SA_NOSTRO','SA_VOSTRO','INTL_VOSTRO','INTERNATIONAL_NOSTRO']

for cat in cats_order:
    group = [a for a in accs if a['category'] == cat]
    print(f'\n=== {cat} ({len(group)}) ===')
    for a in group:
        api_id = a.get('api_id') or 'NOT_REGISTERED'
        line = '  {:<35s} {:4s}  {:<38s}  api_id={}'.format(
            a['key'], a['currency'], a['bank_name'], api_id)
        print(line)

# --- Accounts with no api_id ---
no_api = [a for a in accs if not a.get('api_id')]
print('\n=== ACCOUNTS WITH NO api_id ({}) ==='.format(len(no_api)))
for a in no_api:
    print('  {:<35s} {:<20s} {}'.format(a['key'], a['category'], a['bank_name']))

# --- Correspondent routing coverage ---
corr_accs = [a for a in accs if a['category'] == 'CORRESPONDENT']
corr_routes = {k: v for k, v in rt.items() if 'MT202' in k or 'CORRESPONDENT' in k}
print('\n=== CORRESPONDENT ROUTING ({} routes, {} accounts) ==='.format(
    len(corr_routes), len(corr_accs)))
for rail, acct_key in sorted(corr_routes.items()):
    details = next((a for a in corr_accs if a['key'] == acct_key), None)
    vault = details['vault_id'] if details else 'N/A'
    bank = details['bank_name'] if details else 'N/A'
    api = (details.get('api_id') or 'NOT_REG') if details else 'N/A'
    print('  {:<35s} -> {:<25s}  api={}'.format(rail, acct_key, api))

# --- Coverage check: every correspondent account has MT202+CORR route ---
print('\n=== CORRESPONDENT COVERAGE CHECK ===')
routed = set(corr_routes.values())
for a in corr_accs:
    key = a['key']
    cur = a['currency']
    mt202 = rt.get(cur + '/MT202')
    corr = rt.get(cur + '/CORRESPONDENT')
    status = 'OK' if key in routed else 'MISSING'
    print('  {:<35s} MT202={:<25s} CORR={:<25s} {}'.format(
        key, str(mt202), str(corr), status))

# --- Operational routing coverage ---
ops_accs = [a for a in accs if a['category'] == 'OPERATIONAL']
ops_routes = {k: v for k, v in rt.items() if 'OPERATIONS' in k or 'OPS' in k}
print('\n=== OPERATIONAL ROUTING ({} routes, {} accounts) ==='.format(
    len(ops_routes), len(ops_accs)))
for rail, acct_key in sorted(ops_routes.items()):
    details = next((a for a in ops_accs if a['key'] == acct_key), None)
    api = (details.get('api_id') or 'NOT_REG') if details else 'N/A'
    print('  {:<35s} -> {:<25s}  api={}'.format(rail, acct_key, api))

# --- Treasury routing coverage ---
treas_accs = [a for a in accs if a['category'] == 'TREASURY_SUB']
treas_routes = {k: v for k, v in rt.items()
                if any(x in k for x in ['RESERVE','FX','LIQUIDITY','COLLATERAL'])}
print('\n=== TREASURY ROUTING ({} routes, {} accounts) ==='.format(
    len(treas_routes), len(treas_accs)))
for rail, acct_key in sorted(treas_routes.items()):
    details = next((a for a in treas_accs if a['key'] == acct_key), None)
    api = (details.get('api_id') or 'NOT_REG') if details else 'N/A'
    print('  {:<35s} -> {:<25s}  api={}'.format(rail, acct_key, api))

# --- Settlement routing coverage ---
settle_accs = [a for a in accs if a['category'] == 'SETTLEMENT']
settle_routes = {k: v for k, v in rt.items()
                 if 'SETTLEMENT' in k or 'SETTLE' in k or 'FEDWIRE' in k
                 or 'TARGET2' in k or 'CHAPS' in k or 'RITS' in k
                 or 'RTGS' in k or 'PCHC' in k or 'CIPS' in k or 'SIC' in k
                 or 'EFT_SETTLE' in k or 'FPS_SETTLE' in k or 'ACH_SETTLE' in k}
print('\n=== SETTLEMENT ROUTING ({} routes, {} accounts) ==='.format(
    len(settle_routes), len(settle_accs)))
for rail, acct_key in sorted(settle_routes.items()):
    details = next((a for a in settle_accs if a['key'] == acct_key), None)
    api = (details.get('api_id') or 'NOT_REG') if details else 'N/A'
    print('  {:<35s} -> {:<25s}  api={}'.format(rail, acct_key, api))

# --- Check for SUSPENSE / POSTING_QUEUE accounts in routing file ---
from nostro_settlement_routing import ALL_ACCOUNTS_GLOBAL as ALL_ACCOUNTS
all_keys = set(a['key'] for a in accs)
missing_in_manifest = []
for k in ALL_ACCOUNTS:
    if k not in all_keys:
        missing_in_manifest.append(k)
print('\n=== KEYS IN nostro_settlement_routing NOT IN MANIFEST ({}) ==='.format(
    len(missing_in_manifest)))
for k in missing_in_manifest:
    print('  ' + k)

print('\n=== SUMMARY ===')
print('Total deployed: {}'.format(len(accs)))
print('With api_id:    {}'.format(len([a for a in accs if a.get('api_id')])))
print('Without api_id: {}'.format(len(no_api)))
