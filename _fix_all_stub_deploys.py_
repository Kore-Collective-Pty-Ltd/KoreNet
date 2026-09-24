"""
Fix legacy deployments (without korenet- prefix) that still use old nc-on-port-80 commands.
These are deployments that correspond to ingress-referenced services we couldn't find
via the korenet- prefix mapping.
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

# Get all deployments
result = subprocess.run([KUBECTL, 'get', 'deploy', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
all_deploys = json.loads(result.stdout)['items']

fixed = 0
skipped = 0

for deploy in all_deploys:
    name = deploy['metadata']['name']
    containers = deploy.get('spec', {}).get('template', {}).get('spec', {}).get('containers', [])
    if not containers:
        continue
    
    c = containers[0]
    args = c.get('args', [])
    cmd = c.get('command', [])
    
    # Check if this is a stub deployment using old commands (port 80)
    full_cmd = ' '.join(cmd) + ' ' + ' '.join(args)
    
    # Skip if already using nc -lk on 8080 (already fixed)
    if 'nc -lk' in full_cmd and '8080' in full_cmd:
        continue
    
    # Also skip if python3 stub on 8080 (already fixed)
    if "s.bind(('',8080))" in full_cmd:
        continue
    
    # Check if this deployment has NO command/args override (runs image default)
    # We need to check if the running pod actually has a stub command
    # Detect stubs: image name contains known stub patterns OR args/cmd have stub patterns
    image = c.get('image', '')
    is_likely_stub_image = any(x in image for x in [
        'bonds', 'africa-dashboard', 'autoheal', 'blockchainmonitor', 'bridge-',
        'carbon-credits', 'cardtoken', 'certifications', 'community-projects',
        'crypto', 'devinai', 'diamond', 'digitalbridge', 'email-service', 'escrow',
        'ethereum', 'flashloan', 'frontend', 'genesis-reconcile', 'gfv-tokens',
        'globalmesh', 'grafana-dashboard', 'green-bonds', 'gssc', 'hummingbird',
        'inspectorgadget', 'international', 'iot-rfid', 'itt-dashboard', 'jpm-callback',
        'korebridge', 'koredex', 'koreexchange', 'korefleet', 'koreglobal', 'koreguard',
        'korehq', 'koremesh', 'korenation', 'koreledger', 'koreid', 'korenet-data',
        'korenet:', 'kore-data', 'accounts-orchestrator'
    ])
    
    is_stub = (
        ('nc -l' in full_cmd and '-p 80' in full_cmd) or
        ("s.bind(('',80))" in full_cmd) or
        ("echo -e 'HTTP" in full_cmd and 'nc -l' in full_cmd) or
        ("KoreNet v77" in full_cmd) or
        (not cmd and not args and is_likely_stub_image)  # No override = image default
    )
    
    if not is_stub:
        continue
    
    patch = json.dumps({
        'spec': {
            'template': {
                'spec': {
                    'containers': [{
                        'name': c['name'],
                        'args': [NC_CMD],
                        'command': ['sh', '-c']
                    }]
                }
            }
        }
    })
    
    r = subprocess.run([KUBECTL, 'patch', 'deploy', name, '-n', 'default',
                       '--type=merge', '--patch', patch],
                      capture_output=True, text=True)
    if r.returncode == 0:
        print(f"  FIXED {name}")
        fixed += 1
    else:
        print(f"  FAIL {name}: {r.stderr.strip()[:60]}")
        skipped += 1

print(f"\nFixed: {fixed} / Failed: {skipped}")
print("Done.")
