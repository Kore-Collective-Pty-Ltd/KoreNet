import subprocess, json

CMD_OVERRIDE = ['gunicorn', '--bind', '0.0.0.0:8090', '--workers', '2', '--timeout', '60', '--access-logfile', '-', 'app:app']

def kget(args):
    return subprocess.run(['kubectl'] + args, capture_output=True, text=True)

def kpatch(dep, patch_obj):
    return subprocess.run(
        ['kubectl', 'patch', 'deployment', dep, '-n', 'default', '-p', json.dumps(patch_obj)],
        capture_output=True, text=True
    )

# Get current sidecar container name for alie and azureaifoundry
for dep in ['alie', 'azureaifoundry']:
    r = kget(['get', 'deployment', dep, '-n', 'default', '-o', 'json'])
    if r.returncode != 0:
        print(dep + ': FAIL to get deployment:', r.stderr[:80])
        continue
    d = json.loads(r.stdout)
    containers = d['spec']['template']['spec']['containers']
    print('=== ' + dep + ' containers ===')
    sidecar_name = None
    for c in containers:
        cmd = c.get('command', None)
        print('  ' + c['name'] + ' image=' + c['image'] + ' cmd=' + str(cmd))
        if c['name'] == 'african-ai-sidecar':
            sidecar_name = c['name']
            if cmd:
                print('  -> command override PRESENT')
            else:
                print('  -> command override MISSING — will patch')
    
    if sidecar_name and not cmd:
        patch = {'spec': {'template': {'spec': {'containers': [{'name': sidecar_name, 'command': CMD_OVERRIDE}]}}}}
        pr = kpatch(dep, patch)
        print('patch ' + dep + ':', 'OK' if pr.returncode == 0 else 'FAIL: ' + pr.stderr[:200])
    elif sidecar_name and cmd:
        print('command override already present, forcing rollout restart')
        rr = kget(['rollout', 'restart', 'deployment/' + dep, '-n', 'default'])
        print('rollout restart ' + dep + ':', 'OK' if rr.returncode == 0 else rr.stderr[:100])
