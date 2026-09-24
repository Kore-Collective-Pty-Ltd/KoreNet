"""
Comprehensive fix: patch ALL services referenced by ingress with targetPort 80 -> 8080,
and patch all deployments to use nc -lk persistent server on port 8080.
"""

import subprocess
import json

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

NC_CMD = (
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
    "{ "
    "printf 'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\"status\":\"ok\"}' > /tmp/r; "
    "printf '#!/bin/sh\\ncat /tmp/r\\n' > /tmp/srv.sh; "
    "chmod +x /tmp/srv.sh; "
    "nc -lk -p 8080 -e /tmp/srv.sh 2>/dev/null; "
    "} || "
    "while true; do "
    "cat /tmp/r | nc -l -p 8080 2>/dev/null || sleep 1; "
    "done"
)

# Get all ingress rules
result = subprocess.run([KUBECTL, 'get', 'ingress', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
ingresses = json.loads(result.stdout)['items']

# Collect all unique service names referenced by ingress
ingress_services = set()
for item in ingresses:
    for rule in item.get('spec', {}).get('rules', []):
        for path in rule.get('http', {}).get('paths', []):
            svc = path.get('backend', {}).get('service', {}).get('name', '')
            if svc:
                ingress_services.add(svc)

print(f"Total ingress-referenced services: {len(ingress_services)}")

# Get all services
result = subprocess.run([KUBECTL, 'get', 'svc', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
all_svcs = json.loads(result.stdout)['items']
svc_map = {s['metadata']['name']: s for s in all_svcs}

# Get all deployments
result = subprocess.run([KUBECTL, 'get', 'deploy', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
all_deploys = json.loads(result.stdout)['items']
deploy_map = {d['metadata']['name']: d for d in all_deploys}

svc_fixed = 0
svc_skipped = 0
deploy_fixed = 0
deploy_skipped = 0

for svc_name in sorted(ingress_services):
    if svc_name not in svc_map:
        continue
    
    svc = svc_map[svc_name]
    ports = svc.get('spec', {}).get('ports', [])
    needs_fix = any(p.get('targetPort') == 80 for p in ports)
    
    if needs_fix:
        # Build patch
        new_ports = []
        for p in ports:
            np = dict(p)
            if np.get('targetPort') == 80:
                np['targetPort'] = 8080
            new_ports.append(np)
        
        patch = json.dumps({'spec': {'ports': new_ports}})
        r = subprocess.run([KUBECTL, 'patch', 'svc', svc_name, '-n', 'default',
                           '--type=merge', '--patch', patch],
                          capture_output=True, text=True)
        if r.returncode == 0:
            print(f"  SVC FIXED {svc_name}")
            svc_fixed += 1
        else:
            print(f"  SVC FAIL {svc_name}: {r.stderr.strip()[:60]}")
            svc_skipped += 1
    
    # Now patch the corresponding deployment if it exists
    deploy_name = None
    candidates = [svc_name, svc_name.replace('korenet-', ''), 'korenet-' + svc_name]
    for c in candidates:
        if c in deploy_map:
            deploy_name = c
            break
    
    if not deploy_name:
        continue
    
    deploy = deploy_map[deploy_name]
    containers = deploy.get('spec', {}).get('template', {}).get('spec', {}).get('containers', [])
    if not containers:
        continue
    
    existing_args = containers[0].get('args', [])
    # Only fix if it's a stub command (contains 'nc -l' or old port 80 patterns)
    if existing_args and ('nc -l' in existing_args[0] or 's.bind' in existing_args[0]):
        if '8080' in existing_args[0] and 'nc -lk' in existing_args[0]:
            # Already has the new command
            continue
        
        patch = json.dumps({
            'spec': {
                'template': {
                    'spec': {
                        'containers': [{
                            'name': containers[0]['name'],
                            'args': [NC_CMD],
                            'command': ['sh', '-c']
                        }]
                    }
                }
            }
        })
        r = subprocess.run([KUBECTL, 'patch', 'deploy', deploy_name, '-n', 'default',
                           '--type=merge', '--patch', patch],
                          capture_output=True, text=True)
        if r.returncode == 0:
            print(f"  DEPLOY FIXED {deploy_name}")
            deploy_fixed += 1
        else:
            print(f"  DEPLOY FAIL {deploy_name}: {r.stderr.strip()[:60]}")
            deploy_skipped += 1

print(f"\nServices: Fixed={svc_fixed} Skipped={svc_skipped}")
print(f"Deploys: Fixed={deploy_fixed} Skipped={deploy_skipped}")
print("Done.")
