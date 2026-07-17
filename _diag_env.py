import json

def envinfo(f):
    d = json.load(open(f))
    c = d['spec']['template']['spec']['containers'][0]
    env = {}
    for e in c.get('env', []):
        if e.get('valueFrom', {}).get('secretKeyRef'):
            ref = e['valueFrom']['secretKeyRef']
            env[e['name']] = 'secretRef:' + ref['name'] + '/' + ref['key']
        elif 'value' in e:
            env[e['name']] = 'value'
        else:
            env[e['name']] = 'other'
    ef = [x.get('secretRef', {}).get('name') or x.get('configMapRef', {}).get('name') for x in c.get('envFrom', [])]
    return env, ef

abe, abef = envinfo('_ab.json')
mre, mref = envinfo('_mr2.json')
print('acquisition-bond envFrom:', abef)
print('module-registry envFrom:', mref)
print()
keys = ['Storage', 'ServiceBus', 'STORAGE', 'SERVICEBUS']
print('Storage/SB in acquisition-bond:', {k: v for k, v in abe.items() if any(s in k for s in keys)})
print('Storage/SB in module-registry:', {k: v for k, v in mre.items() if any(s in k for s in keys)})
print()
print('env keys ONLY in acquisition-bond (missing from module-registry):')
for k in sorted(set(abe) - set(mre)):
    print('  ', k, '=', abe[k])
