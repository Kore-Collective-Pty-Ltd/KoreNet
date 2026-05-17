"""
Bulk patch: add KORENET_ADMIN_PASSWORD secretKeyRef to all korenet namespace deployments that are missing it.
Uses kubectl set env --from=secret which handles null/missing env arrays correctly.
"""
import subprocess, sys, json

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'
NAMESPACE = 'korenet'
SECRET = 'korenet-secrets'
KEY = 'KORENET_ADMIN_PASSWORD'

# Get all deployments
r = subprocess.run([KUBECTL, 'get', 'deployments', '-n', NAMESPACE, '-o', 'json'],
                   capture_output=True, text=True)
if r.returncode != 0:
    print(f"ERROR getting deployments: {r.stderr}")
    sys.exit(1)

depls = json.loads(r.stdout)['items']
print(f"Total deployments: {len(depls)}")

missing = []
for d in depls:
    name = d['metadata']['name']
    envs = d['spec']['template']['spec']['containers'][0].get('env') or []
    names = [e['name'] for e in envs]
    if KEY not in names:
        missing.append(name)

print(f"Missing {KEY}: {len(missing)}")

ok = 0; skip = 0; fail = 0
for name in missing:
    r = subprocess.run(
        [KUBECTL, 'set', 'env', f'deployment/{name}', '-n', NAMESPACE,
         f'--from=secret/{SECRET}', f'--keys={KEY}'],
        capture_output=True, text=True
    )
    if r.returncode == 0:
        ok += 1
        if ok % 20 == 0:
            print(f"  Progress: {ok}/{len(missing)} ok")
    elif 'not patched' in r.stdout or 'unchanged' in r.stdout:
        skip += 1
    else:
        fail += 1
        print(f"  FAIL {name}: {r.stderr.strip() or r.stdout.strip()}")

print(f"\nDone: ok={ok} skip={skip} fail={fail} / {len(missing)} total")
