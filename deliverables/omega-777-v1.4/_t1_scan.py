import os, json, re, datetime

root = r'C:/Users/BryanMaiden/source/repos/Kore-Collective-Pty-Ltd/KoreNet'
out = {'scannedAtUtc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
       'services': {}, 'k8s_manifests': [], 'config': {}, 'modules': []}

svc_dir = os.path.join(root, 'services')
if os.path.isdir(svc_dir):
    for name in sorted(os.listdir(svc_dir)):
        p = os.path.join(svc_dir, name)
        if not os.path.isdir(p):
            continue
        files = [f for f in os.listdir(p) if os.path.isfile(os.path.join(p, f))]
        out['services'][name] = {
            'files': files[:30],
            'has_k8s': 'k8s.yaml' in files,
            'has_dockerfile': 'Dockerfile' in files,
            'has_tests': os.path.isdir(os.path.join(p, 'tests')),
        }

imgs = []
for dirpath, dirs, files in os.walk(root):
    dirs[:] = [d for d in dirs if d not in ('.git', 'node_modules', 'bin', 'obj', '.vs', '__pycache__', '.venv')]
    for f in files:
        if f in ('k8s.yaml', 'deployment.yaml', 'deploy.yaml') or f.endswith('.k8s.yaml'):
            fp = os.path.join(dirpath, f)
            try:
                txt = open(fp, encoding='utf-8', errors='replace').read()
            except Exception:
                continue
            found = re.findall(r'image:\s*(\S+)', txt)
            if found:
                imgs.append({'file': fp.replace('\\', '/'), 'images': found[:6]})
out['k8s_manifests'] = imgs

for name in sorted(os.listdir(root)):
    p = os.path.join(root, name)
    if os.path.isdir(p) and (name.endswith('.Module') or name.startswith('Kore') or name.endswith('.API') or name.endswith('.Services') or name.startswith('Fabric')):
        out['modules'].append(name)

for cd in ('config', 'deploy', 'orchestration', 'runbooks', 'schemas', 'tests'):
    p = os.path.join(root, cd)
    if os.path.isdir(p):
        out['config'][cd] = sorted(os.listdir(p))[:80]

dst = os.path.join(root, 'deliverables', 'omega-777-v1.4', '_t1_repo_inventory.json')
json.dump(out, open(dst, 'w'), indent=2)
print('services:', len(out['services']), 'k8s manifests:', len(out['k8s_manifests']), 'modules:', len(out['modules']))
