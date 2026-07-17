"""
Add AZURE_SERVICEBUS_CONNECTION_STRING and ConnectionStrings__ServiceBus to all
korenet deployments that are missing them.
Source: korenet-secrets key 'azure-servicebus-connection-string'
"""
import subprocess, sys, json

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'
NAMESPACE = 'korenet'
SECRET = 'korenet-secrets'
SECRET_KEY = 'azure-servicebus-connection-string'

VARS_TO_ADD = [
    'AZURE_SERVICEBUS_CONNECTION_STRING',
    'ConnectionStrings__ServiceBus',
    'AzureServiceBus__ConnectionString',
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
    missing = [v for v in VARS_TO_ADD if v not in env_names]
    if missing:
        needs_patch.append((name, missing))

print(f"Deployments needing ServiceBus env vars: {len(needs_patch)}")

ok = 0; fail = 0
for name, missing_vars in needs_patch:
    for var_name in missing_vars:
        patch = [{"op": "add",
                  "path": "/spec/template/spec/containers/0/env/-",
                  "value": {"name": var_name,
                             "valueFrom": {"secretKeyRef": {"name": SECRET, "key": SECRET_KEY}}}}]
        patch_str = json.dumps(patch)
        import tempfile, os
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write(patch_str)
            tmp = f.name
        r = subprocess.run(
            [KUBECTL, 'patch', 'deployment', name, '-n', NAMESPACE,
             '--type=json', f'--patch-file={tmp}'],
            capture_output=True, text=True
        )
        os.unlink(tmp)
        if r.returncode == 0:
            ok += 1
        else:
            fail += 1
            if fail <= 5:
                print(f"  FAIL {name}/{var_name}: {r.stderr.strip()}")
    if (ok + fail) % 60 == 0 and ok > 0:
        print(f"  Progress: {ok} ok, {fail} fail")

print(f"\nDone: ok={ok} fail={fail} across {len(needs_patch)} deployments")
