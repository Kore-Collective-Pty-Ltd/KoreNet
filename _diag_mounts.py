import json

d = json.load(open('_alldeploys.json'))

# reference mounts from acquisition-bond
for dep in d['items']:
    if dep['metadata']['name'] == 'acquisition-bond':
        ref = dep['spec']['template']['spec']['containers'][0]['volumeMounts']
        cfg = [m for m in ref if m['mountPath'].startswith('/config')]
        print('REFERENCE /config mounts:')
        print(json.dumps(cfg))

print('--- BROKEN (have sentinel-config volume, missing /config mount) ---')
broken = []
for dep in d['items']:
    name = dep['metadata']['name']
    spec = dep['spec']['template']['spec']
    vols = [v['name'] for v in spec.get('volumes', [])]
    c = spec['containers'][0]
    mounts = c.get('volumeMounts', [])
    has_cfg = any(m['mountPath'].startswith('/config') for m in mounts)
    if 'sentinel-config' in vols and not has_cfg:
        broken.append(name)
        print(' ', name)
print('TOTAL BROKEN:', len(broken))
print('LIST:', ','.join(broken))
