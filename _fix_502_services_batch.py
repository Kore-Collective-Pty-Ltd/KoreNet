"""
Batch fix: patch all services listed in _services_to_fix_502.json to change targetPort from 8080 to 80.
The stub containers (nc-based) listen on port 80, not 8080.
"""

import subprocess
import json
import os
import glob

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

with open(r'C:\Code\KoreNet\KoreNet\_services_to_fix_502.json') as f:
    services = json.load(f)

# Deduplicate by service name
seen = set()
unique_services = []
for item in services:
    svc = item['svc']
    if svc not in seen:
        seen.add(svc)
        unique_services.append(svc)

print(f"Unique services to fix: {len(unique_services)}")

fixed = []
failed = []

for svc_name in unique_services:
    # Get current service spec
    result = subprocess.run([KUBECTL, 'get', 'svc', svc_name, '-n', 'default', '-o', 'json'],
                            capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  SKIP {svc_name}: not found")
        failed.append((svc_name, 'not found'))
        continue
    
    svc = json.loads(result.stdout)
    ports = svc['spec'].get('ports', [])
    
    # Build patched ports: change targetPort 8080 -> 80
    patched = False
    new_ports = []
    for p in ports:
        tp = p.get('targetPort', '')
        if str(tp) == '8080':
            p['targetPort'] = 80
            patched = True
        new_ports.append(p)
    
    if not patched:
        print(f"  SKIP {svc_name}: no targetPort=8080 found")
        continue
    
    # Write patch file
    patch = {"spec": {"ports": new_ports}}
    patch_file = f'C:\\Code\\KoreNet\\KoreNet\\_svcpatch_{svc_name}.json'
    with open(patch_file, 'w') as pf:
        json.dump(patch, pf)
    
    # Apply patch
    result = subprocess.run([KUBECTL, 'patch', 'svc', svc_name, '-n', 'default',
                             '--type=merge', f'--patch-file={patch_file}'],
                            capture_output=True, text=True)
    if result.returncode == 0:
        print(f"  FIXED {svc_name}")
        fixed.append(svc_name)
    else:
        print(f"  FAILED {svc_name}: {result.stderr.strip()}")
        failed.append((svc_name, result.stderr.strip()))

print(f"\nFixed: {len(fixed)}")
print(f"Failed: {len(failed)}")
if failed:
    for item in failed:
        print(f"  {item}")

# Cleanup patch files
for pf in glob.glob('C:\\Code\\KoreNet\\KoreNet\\_svcpatch_*.json'):
    try: os.remove(pf)
    except: pass
print("Done.")
