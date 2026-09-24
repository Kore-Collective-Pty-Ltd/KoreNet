"""
Fix targetPort for ALL legacy (non-korenet-prefixed) services that still use port 80.
These are the services referenced by ingress that correspond to legacy deployments.
"""

import subprocess
import json

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

# Get all services
result = subprocess.run([KUBECTL, 'get', 'svc', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
all_svcs = json.loads(result.stdout)['items']

fixed = 0
already_ok = 0

for svc in all_svcs:
    name = svc['metadata']['name']
    # Skip korenet- prefixed (already fixed) and system services
    if name.startswith('korenet-') or name in ('kubernetes',):
        continue
    
    ports = svc.get('spec', {}).get('ports', [])
    needs_fix = False
    new_ports = []
    for p in ports:
        tp = p.get('targetPort', p.get('port', 80))
        if str(tp) == '80' or tp == 80:
            needs_fix = True
            p_copy = dict(p)
            p_copy['targetPort'] = 8080
            new_ports.append(p_copy)
        else:
            new_ports.append(p)
    
    if not needs_fix:
        already_ok += 1
        continue
    
    patch = json.dumps({'spec': {'ports': new_ports}})
    r = subprocess.run([KUBECTL, 'patch', 'svc', name, '-n', 'default',
                       '--type=merge', '--patch', patch],
                      capture_output=True, text=True)
    if r.returncode == 0:
        print(f"  FIXED: {name}")
        fixed += 1
    else:
        print(f"  FAIL: {name}: {r.stderr.strip()[:60]}")

print(f"\nFixed: {fixed} / Already OK: {already_ok}")
print("Done.")
