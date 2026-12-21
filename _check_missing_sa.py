import subprocess, json

r = subprocess.run(['kubectl.exe','get','deployment','-n','default','-o','json'], capture_output=True, text=True)
items = json.loads(r.stdout)['items']

sa_names = set()
deploy_with_sa = []
for item in items:
    sa = item.get('spec',{}).get('template',{}).get('spec',{}).get('serviceAccountName','')
    if sa and sa != 'default':
        sa_names.add(sa)
        deploy_with_sa.append((item['metadata']['name'], sa))

print(f'Unique non-default SAs referenced: {len(sa_names)}')
print(f'Deployments with non-default SA: {len(deploy_with_sa)}')

r2 = subprocess.run(['kubectl.exe','get','serviceaccount','-n','default','-o','json'], capture_output=True, text=True)
existing_sas = {i['metadata']['name'] for i in json.loads(r2.stdout)['items']}

missing = sa_names - existing_sas
print(f'Missing SAs: {len(missing)}')
for s in sorted(missing)[:30]:
    print(f'  {s}')
