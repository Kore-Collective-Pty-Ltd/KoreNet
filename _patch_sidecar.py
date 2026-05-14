import subprocess, json, sys

r = subprocess.run(['kubectl','get','deployments','-n','default','-o','json'], capture_output=True, text=True)
d = json.loads(r.stdout)
affected = [i['metadata']['name'] for i in d['items'] if any(c['name']=='african-ai-sidecar' for c in i['spec']['template']['spec']['containers'])]
print(f'Affected deployments: {len(affected)}', flush=True)

patch = json.dumps({
    'spec': {
        'template': {
            'spec': {
                'containers': [{
                    'name': 'african-ai-sidecar',
                    'command': ['gunicorn','--bind','0.0.0.0:8090','--workers','2','--timeout','60','--access-logfile','-','app:app']
                }]
            }
        }
    }
})

ok, fail = 0, 0
for name in affected:
    r = subprocess.run(['kubectl','patch','deployment',name,'-n','default','-p',patch], capture_output=True, text=True)
    if r.returncode == 0:
        ok += 1
        print(f'  OK: {name}', flush=True)
    else:
        fail += 1
        print(f'FAIL: {name}: {r.stderr.strip()}', flush=True)

print(f'\nDone: {ok} patched OK, {fail} failed', flush=True)
