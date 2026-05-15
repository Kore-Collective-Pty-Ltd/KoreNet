import subprocess, json

def kget(args):
    return subprocess.run(['kubectl'] + args, capture_output=True, text=True)

# Check current deployment spec for alie and azureaifoundry
for dep in ['alie', 'azureaifoundry']:
    r = kget(['get', 'deployment', dep, '-n', 'default', '-o', 'json'])
    if r.returncode != 0:
        print(dep + ' get FAIL:', r.stderr[:100])
        continue
    d = json.loads(r.stdout)
    print('=== deployment/' + dep + ' spec ===')
    for c in d['spec']['template']['spec']['containers']:
        print('  container:', c['name'])
        print('    image:', c['image'])
        print('    command:', c.get('command', '(not set)'))
        for pname in ['livenessProbe', 'readinessProbe']:
            p = c.get(pname, {})
            hg = p.get('httpGet', {})
            print('    ' + pname + ':', hg.get('port', '?'))

# Check crashing pods' sidecar logs
print()
pods = ['alie-6476d4645c-8p9r6', 'azureaifoundry-7574677fd7-5hw22']
for pod in pods:
    print('=== ' + pod + ' african-ai-sidecar logs ===')
    r = kget(['logs', pod, '-n', 'default', '-c', 'african-ai-sidecar', '--tail=20'])
    print(r.stdout if r.stdout else '[no current logs]')
    print('=== ' + pod + ' african-ai-sidecar PREVIOUS logs ===')
    rp = kget(['logs', pod, '-n', 'default', '-c', 'african-ai-sidecar', '--tail=20', '--previous'])
    print(rp.stdout if rp.stdout else '[no prev] ' + rp.stderr[:200])
