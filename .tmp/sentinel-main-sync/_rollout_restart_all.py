"""
Force rollout restart of all 48 stub deployments to pick up the 8080 port command.
Uses kubectl rollout restart which adds a restart annotation to force pod replacement.
"""

import subprocess
import json

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

with open(r'C:\Code\KoreNet\KoreNet\_services_to_fix_502.json') as f:
    services = json.load(f)

seen = set()
unique_services = []
for item in services:
    svc = item['svc']
    if svc not in seen:
        seen.add(svc)
        unique_services.append(svc)

if 'koreid' not in seen:
    unique_services.append('koreid')

# Get all deployments
result = subprocess.run([KUBECTL, 'get', 'deploy', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
deploys = json.loads(result.stdout)['items']
deploy_by_name = {d['metadata']['name']: d for d in deploys}

restarted = []
skipped = []

for svc_name in unique_services:
    deploy_name = None
    candidates = [svc_name, svc_name.replace('korenet-', ''), svc_name.replace('kore-', '')]
    for c in candidates:
        if c in deploy_by_name:
            deploy_name = c
            break

    if not deploy_name:
        print(f"  SKIP {svc_name}: no matching deployment")
        skipped.append(svc_name)
        continue

    result = subprocess.run([KUBECTL, 'rollout', 'restart', f'deploy/{deploy_name}',
                             '-n', 'default'],
                            capture_output=True, text=True)
    if result.returncode == 0:
        print(f"  RESTART {deploy_name}")
        restarted.append(deploy_name)
    else:
        print(f"  FAILED {deploy_name}: {result.stderr.strip()[:80]}")
        skipped.append(svc_name)

print(f"\nRestarted: {len(restarted)} / Skipped: {len(skipped)}")
print("Done.")
