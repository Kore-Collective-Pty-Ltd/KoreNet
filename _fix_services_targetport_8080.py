"""
Batch fix: patch all stub services to change targetPort from 80 -> 8080.
The stub containers now listen on port 8080 (bindable by non-root), not port 80.

This reverses the prior patch that set targetPort=80, and now aligns with the
new NC_CMD that runs on port 8080.

Includes koreid (has targetPort:80 on its http port).
"""

import subprocess
import json
import glob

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

# Also include koreid
if 'koreid' not in seen:
    unique_services.append('koreid')

print(f"Services to fix: {len(unique_services)}")

fixed = []
skipped = []
failed = []

for svc_name in unique_services:
    result = subprocess.run([KUBECTL, 'get', 'svc', svc_name, '-n', 'default', '-o', 'json'],
                            capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  SKIP {svc_name}: not found")
        skipped.append(svc_name)
        continue

    svc = json.loads(result.stdout)
    ports = svc['spec'].get('ports', [])

    # Change any targetPort=80 -> 8080
    patched = False
    for p in ports:
        tp = p.get('targetPort', '')
        if str(tp) == '80':
            p['targetPort'] = 8080
            patched = True

    if not patched:
        print(f"  SKIP {svc_name}: no targetPort=80 found (already 8080?)")
        skipped.append(svc_name)
        continue

    patch = {"spec": {"ports": ports}}
    patch_file = f'C:\\Code\\KoreNet\\KoreNet\\_svcpatch8080_{svc_name}.json'
    with open(patch_file, 'w') as pf:
        json.dump(patch, pf)

    result = subprocess.run([KUBECTL, 'patch', 'svc', svc_name, '-n', 'default',
                             '--type=merge', f'--patch-file={patch_file}'],
                            capture_output=True, text=True)
    if result.returncode == 0:
        print(f"  FIXED {svc_name}")
        fixed.append(svc_name)
    else:
        print(f"  FAILED {svc_name}: {result.stderr.strip()[:100]}")
        failed.append(svc_name)

for pf in glob.glob('C:\\Code\\KoreNet\\KoreNet\\_svcpatch8080_*.json'):
    try:
        import os; os.remove(pf)
    except: pass

print(f"\nFixed: {len(fixed)} / Skipped: {len(skipped)} / Failed: {len(failed)}")
print("Done.")
