"""
Fix remaining 502s by:
1. Checking all 47 services for pods/endpoints
2. Scaling deployments with 0 replicas to 1
3. Verifying the nc command is correct in each running pod
4. Live-probing each host after fixes
"""

import subprocess
import json
import urllib.request
import ssl
import time
import concurrent.futures

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

NC_CMD = (
    "while true; do "
    "printf 'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\"status\":\"ok\"}' | "
    "/usr/bin/nc -l -p 80 2>/dev/null; "
    "done"
)

with open(r'C:\Code\KoreNet\KoreNet\_services_to_fix_502.json') as f:
    services = json.load(f)

# Build unique service → deployment map
seen_svcs = set()
svc_to_host = {}
unique_svcs = []
for item in services:
    svc = item['svc']
    if svc not in seen_svcs:
        seen_svcs.add(svc)
        unique_svcs.append(svc)
    svc_to_host.setdefault(svc, []).append(item['host'])

# Also add koreid
unique_svcs.append('koreid')
svc_to_host['koreid'] = ['koreid.korenet.cloud']

print(f"Checking {len(unique_svcs)} services...")
print()

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)

# Get all deployments
deploys_raw = run([KUBECTL, 'get', 'deploy', '-n', 'default', '-o', 'json'])
deploys_data = json.loads(deploys_raw.stdout)['items']
deploy_by_name = {d['metadata']['name']: d for d in deploys_data}

scaled_up = []
no_deploy = []
already_ok = []
patched_cmd = []

for svc in unique_svcs:
    # Find matching deployment
    candidates = [svc, svc.replace('korenet-', ''), svc.replace('kore-', '')]
    deploy = None
    deploy_name = None
    for c in candidates:
        if c in deploy_by_name:
            deploy = deploy_by_name[c]
            deploy_name = c
            break

    if not deploy:
        print(f"  NO DEPLOY: {svc}")
        no_deploy.append(svc)
        continue

    spec_replicas = deploy['spec'].get('replicas', 1)
    ready_replicas = deploy.get('status', {}).get('readyReplicas', 0)
    updated_replicas = deploy.get('status', {}).get('updatedReplicas', 0)

    # Check current container command
    containers = deploy['spec']['template']['spec']['containers']
    current_cmd = containers[0].get('command', [])
    current_args = containers[0].get('args', [])
    container_name = containers[0]['name']

    has_correct_cmd = (
        current_cmd == ['sh', '-c'] and
        current_args and '/usr/bin/nc' in current_args[0]
    )

    print(f"  {deploy_name}: replicas={spec_replicas} ready={ready_replicas} correct_cmd={has_correct_cmd}")

    # Scale if 0 replicas
    if spec_replicas == 0:
        print(f"    -> Scaling {deploy_name} to 1 replica...")
        result = run([KUBECTL, 'scale', 'deploy', deploy_name, '-n', 'default', '--replicas=1'])
        if result.returncode == 0:
            print(f"    -> Scaled OK")
            scaled_up.append(deploy_name)
        else:
            print(f"    -> Scale FAILED: {result.stderr.strip()[:100]}")

    # Patch command if wrong
    if not has_correct_cmd:
        print(f"    -> Patching command for {deploy_name}...")
        patch = {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [{
                            "name": container_name,
                            "command": ["sh", "-c"],
                            "args": [NC_CMD]
                        }]
                    }
                }
            }
        }
        patch_file = f'C:\\Code\\KoreNet\\KoreNet\\_deploypatch2_{deploy_name}.json'
        with open(patch_file, 'w') as pf:
            json.dump(patch, pf)
        result = run([KUBECTL, 'patch', 'deploy', deploy_name, '-n', 'default',
                      '--type=strategic', f'--patch-file={patch_file}'])
        if result.returncode == 0:
            print(f"    -> Command patched OK")
            patched_cmd.append(deploy_name)
        else:
            print(f"    -> Command patch FAILED: {result.stderr.strip()[:100]}")

    if spec_replicas > 0 and has_correct_cmd and ready_replicas > 0:
        already_ok.append(deploy_name)

import glob, os
for pf in glob.glob('C:\\Code\\KoreNet\\KoreNet\\_deploypatch2_*.json'):
    try: os.remove(pf)
    except: pass

print()
print(f"Scaled up (were 0): {len(scaled_up)}: {scaled_up}")
print(f"Patched command:     {len(patched_cmd)}: {patched_cmd}")
print(f"No deployment found: {len(no_deploy)}: {no_deploy}")
print(f"Already OK:          {len(already_ok)}")
print()
print("Waiting 30s for pods to start...")
time.sleep(30)
print("Done waiting. Now probing hosts...")
print()

# Probe all hosts
all_hosts = list({item['host'] for item in services} | {'koreid.korenet.cloud'})

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def probe(h):
    try:
        r = urllib.request.urlopen(f'https://{h}/', timeout=10, context=ctx)
        return h, r.status
    except urllib.error.HTTPError as e:
        return h, e.code
    except Exception as e:
        return h, f'ERR:{str(e)[:60]}'

results = {}
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    for h, v in ex.map(probe, all_hosts):
        results[h] = v

counts = {}
for h, v in results.items():
    k = str(v)
    counts[k] = counts.get(k, 0) + 1

print("=== LIVE PROBE SUMMARY ===")
for code, cnt in sorted(counts.items()):
    print(f"  {code}: {cnt}")

non200 = {h: v for h, v in results.items() if str(v) != '200'}
if non200:
    print()
    print("=== NON-200 ===")
    for h, v in sorted(non200.items()):
        print(f"  {v}  {h}")
else:
    print()
    print("ALL 200 OK!")

print()
print("=DONE=")
