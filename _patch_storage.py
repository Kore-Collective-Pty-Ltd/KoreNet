"""
Add Azure__Storage__ConnectionString to all korenet deployments missing it.
Source: korenet-secrets key 'Azure__Storage__ConnectionString'
"""
import subprocess, sys, json, tempfile, os

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'
NAMESPACE = 'korenet'
SECRET = 'korenet-secrets'

VARS_TO_ADD = [
    ('Azure__Storage__ConnectionString', 'Azure__Storage__ConnectionString'),
]

r = subprocess.run([KUBECTL, 'get', 'deployments', '-n', NAMESPACE, '-o', 'json'],
                   capture_output=True, text=True)
depls = json.loads(r.stdout)['items']
print(f"Total deployments: {len(depls)}")

needs_patch = []
for d in depls:
    name = d['metadata']['name']
    envs = d['spec']['template']['spec']['containers'][0].get('env') or []
    env_names = {e['name'] for e in envs}
    missing = [(vn, sk) for (vn, sk) in VARS_TO_ADD if vn not in env_names]
    if missing:
        needs_patch.append((name, missing))

print(f"Deployments missing Azure__Storage__ConnectionString: {len(needs_patch)}")

ok = 0; fail = 0
for name, missing_vars in needs_patch:
    for (var_name, secret_key) in missing_vars:
        patch = [{"op": "add",
                  "path": "/spec/template/spec/containers/0/env/-",
                  "value": {"name": var_name,
                             "valueFrom": {"secretKeyRef": {"name": SECRET, "key": secret_key}}}}]
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(patch, f)
            tmp = f.name
        r = subprocess.run(
            [KUBECTL, 'patch', 'deployment', name, '-n', NAMESPACE,
             '--type=json', f'--patch-file={tmp}'],
            capture_output=True, text=True
        )
        os.unlink(tmp)
        if r.returncode == 0:
            ok += 1
            if ok % 40 == 0:
                print(f"  Progress: {ok} ok")
        else:
            fail += 1
            if fail <= 5:
                print(f"  FAIL {name}: {r.stderr.strip()}")

print(f"\nDone: ok={ok} fail={fail}")
