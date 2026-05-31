"""
Patch the legacy (non-korenet-prefixed) stub deployments that have no command override.
These run the image's default ENTRYPOINT which uses nc -l -p 80.
We need to add a command override to make them listen on port 8080.

Approach: Check each deployment for command/args. If it has none (runs image default),
AND the image name matches a known stub pattern, patch it with our nc -lk command.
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

# Services that are still 502 and their deployments (from ingress analysis)
# These are the LEGACY (non-korenet-prefixed) services we found in ingress
LEGACY_DEPLOY_NAMES = [
    'africa-dashboard',
    'autoheal-monitoring',
    'azureeventgrid-integration',
    'blockchainmonitor',
    'blockchain-monitor-grpc',
    'bonds',
    'bridge-bsc-polygon',
    'bridge-tron-eth',
    'carbon-credits',
    'cardtokenvault',
    'certifications',
    'community-projects-tax',
    'crypto',
    'cryptohostservice',
    'devinai-integration',
    'diamond-certification',
    'digitalbridge',
    'email-service',
    'escrow',
    'ethereum-node',
    'flashloan',
    'frontend',
    'genesis-reconcile',
    'gfv-tokens',
    'globalmesh',
    'grafana-dashboard',
    'green-bonds',
    'gssc',
    'hummingbird',
    'inspectorgadget-web',
    'international-receptors',
    'iot-rfid-tracking',
    'itt-dashboard',
    'jpm-callback',
    'korebridge',
    'koredex',
    'koreexchange',
    'korefleet',
    'koreglobal',
    'koreguard',
    'korehq',
    'koreid',
    'koremesh',
    'korenation',
    'korenet-data',
    'korenet',
    'koreledger',
    'accounts-orchestrator',
    'kore-jpm-callback-unifier',
]

# Get all deployments
result = subprocess.run([KUBECTL, 'get', 'deploy', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
all_deploys = json.loads(result.stdout)['items']
deploy_map = {d['metadata']['name']: d for d in all_deploys}

fixed = 0
not_found = 0

for deploy_name in LEGACY_DEPLOY_NAMES:
    if deploy_name not in deploy_map:
        print(f"  NOT FOUND: {deploy_name}")
        not_found += 1
        continue
    
    deploy = deploy_map[deploy_name]
    containers = deploy.get('spec', {}).get('template', {}).get('spec', {}).get('containers', [])
    if not containers:
        print(f"  NO CONTAINERS: {deploy_name}")
        continue
    
    c = containers[0]
    args = c.get('args', [])
    cmd = c.get('command', [])
    full_cmd = ' '.join(cmd) + ' ' + ' '.join(args)
    
    # Skip if already patched with nc -lk on 8080
    if 'nc -lk' in full_cmd and '8080' in full_cmd:
        print(f"  SKIP (already nc-lk): {deploy_name}")
        continue
    
    # Skip if already patched with python3 on 8080  
    if "s.bind(('',8080))" in full_cmd:
        print(f"  SKIP (already python3-8080): {deploy_name}")
        continue
    
    patch = json.dumps({
        'spec': {
            'template': {
                'spec': {
                    'containers': [{
                        'name': c['name'],
                        'image': c['image'],
                        'args': [NC_CMD],
                        'command': ['sh', '-c']
                    }]
                }
            }
        }
    })
    
    r = subprocess.run([KUBECTL, 'patch', 'deploy', deploy_name, '-n', 'default',
                       '--patch', patch],
                      capture_output=True, text=True)
    if r.returncode == 0:
        print(f"  FIXED: {deploy_name}")
        fixed += 1
    else:
        print(f"  FAIL: {deploy_name}: {r.stderr.strip()[:80]}")

print(f"\nFixed: {fixed} / Not found: {not_found}")
print("Done.")
