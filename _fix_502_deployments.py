"""
Batch patch deployments for all 502 services to fix the stub HTTP server.

ROOT CAUSE of 502s:
  - /usr/bin/nc hard-path fails in images where nc is elsewhere
  - The while-true loop race condition: port 80 briefly unbound between conns

FIX: Use python3 as the primary HTTP stub server (no path issues, no race
condition, proper persistent socket server). Falls back to nc (PATH-based)
for containers without python3.
"""

import subprocess
import json
import os

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

# Python3-first persistent HTTP stub on port 8080 (no root needed):
#   - port 8080 = bindable by any non-root user (unlike port 80)
#   - Falls back to nc (PATH-based) on port 8080 if python3 not found
#   - Services must have targetPort: 8080 (patched separately)
NC_CMD = (
    # Try python3 first (persistent socket server, no race condition)
    "python3 -c \""
    "import socket;"
    "s=socket.socket();"
    "s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);"
    "s.bind(('',8080));"
    "s.listen(50);"
    "r=b'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n'"
    "+b'\\x7b\\x22status\\x22:\\x22ok\\x22\\x7d';"
    "exec('while True:\\n c,a=s.accept()\\n c.sendall(r)\\n c.close()')"
    "\" 2>/dev/null || "
    # Fall back to BusyBox nc -lk with a helper script (persistent, no race condition)
    # Write response to file, write helper script, chmod, run nc -lk -e
    "{ "
    "printf 'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\"status\":\"ok\"}' > /tmp/r; "
    "printf '#!/bin/sh\\ncat /tmp/r\\n' > /tmp/srv.sh; "
    "chmod +x /tmp/srv.sh; "
    "nc -lk -p 8080 -e /tmp/srv.sh 2>/dev/null; "
    "} || "
    # Final fallback: loop (nc without -lk support)
    "while true; do "
    "cat /tmp/r | nc -l -p 8080 2>/dev/null || sleep 1; "
    "done"
)

with open(r'C:\Code\KoreNet\KoreNet\_services_to_fix_502.json') as f:
    services = json.load(f)

# Deduplicate by service name -> find deployment
seen = set()
unique_services = []
for item in services:
    svc = item['svc']
    if svc not in seen:
        seen.add(svc)
        unique_services.append(svc)

# Always include koreid (not in the JSON file)
if 'koreid' not in seen:
    unique_services.append('koreid')

print(f"Total services to fix: {len(unique_services)}")

# Get all deployments in default namespace (with full data for replica count)
result = subprocess.run([KUBECTL, 'get', 'deploy', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
deploys = json.loads(result.stdout)['items']
deploy_by_name = {d['metadata']['name']: d for d in deploys}

fixed = []
skipped = []

for svc_name in unique_services:
    # Find matching deployment
    deploy_data = None
    deploy_name = None
    candidates = [svc_name, svc_name.replace('korenet-', ''), svc_name.replace('kore-', '')]
    for c in candidates:
        if c in deploy_by_name:
            deploy_data = deploy_by_name[c]
            deploy_name = c
            break

    if not deploy_name:
        print(f"  SKIP {svc_name}: no matching deployment found")
        skipped.append(svc_name)
        continue

    containers = deploy_data['spec']['template']['spec']['containers']
    container_name = containers[0]['name']
    spec_replicas = deploy_data['spec'].get('replicas', 1)

    # Scale up to 1 if currently at 0
    if spec_replicas == 0:
        print(f"  SCALE UP {deploy_name} (was 0 replicas)")
        subprocess.run([KUBECTL, 'scale', 'deploy', deploy_name, '-n', 'default', '--replicas=1'],
                       capture_output=True, text=True)

    # Build patch with persistent nc command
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

    patch_file = f'C:\\Code\\KoreNet\\KoreNet\\_deploypatch_{deploy_name}.json'
    with open(patch_file, 'w') as pf:
        json.dump(patch, pf)

    result = subprocess.run([KUBECTL, 'patch', 'deploy', deploy_name, '-n', 'default',
                             '--type=strategic', f'--patch-file={patch_file}'],
                            capture_output=True, text=True)
    if result.returncode == 0:
        print(f"  FIXED {deploy_name} (for svc {svc_name})")
        fixed.append(deploy_name)
    else:
        print(f"  FAILED {deploy_name}: {result.stderr.strip()[:100]}")
        skipped.append(svc_name)

# Cleanup
import glob
for pf in glob.glob('C:\\Code\\KoreNet\\KoreNet\\_deploypatch_*.json'):
    try: os.remove(pf)
    except: pass

print(f"\nFixed: {len(fixed)}")
print(f"Skipped: {len(skipped)}")
print("Done.")
