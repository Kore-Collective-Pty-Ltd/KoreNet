"""
Update all stub deployments with python3+perl+nc multi-approach HTTP server.
Uses base64-encoded scripts to avoid quoting issues.
"""

import subprocess
import json
import base64

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

# Build base64-encoded scripts to avoid shell quoting issues

# Perl HTTP server
_PERL = (
    "use IO::Socket;\n"
    "my $s=IO::Socket::INET->new(LocalPort=>8080,Type=>SOCK_STREAM,Reuse=>1,Listen=>50)||die $!;\n"
    'my $r="HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\\"status\\":\\"ok\\"}";\n'
    "while(1){my $c=$s->accept||next;print $c $r;close $c}\n"
)
PERL_B64 = base64.b64encode(_PERL.encode()).decode()

# Python3 socket server
_PY = (
    "import socket;"
    "s=socket.socket();"
    "s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);"
    "s.bind(('',8080));"
    "s.listen(50);"
    "r=b'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\"status\":\"ok\"}';"
    "\nexec('\\nwhile True:\\n c,a=s.accept()\\n c.sendall(r)\\n c.close()')"
)
PY_B64 = base64.b64encode(_PY.encode()).decode()

NC_CMD = (
    # Try python3 via base64
    f"echo {PY_B64}|base64 -d|python3 2>/dev/null||"
    # Try perl via base64 (use subshell () instead of {} for sh compatibility)
    f"(echo {PERL_B64}|base64 -d>/tmp/srv.pl;perl /tmp/srv.pl 2>/dev/null)||"
    # Try nc -lk with script
    "(printf 'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\"status\":\"ok\"}' >/tmp/r;"
    "printf '#!/bin/sh\\ncat /tmp/r\\n' >/tmp/s;chmod +x /tmp/s;"
    "nc -lk -p 8080 -e /tmp/s 2>/dev/null)||"
    # nc loop last resort
    "while true;do"
    " printf 'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\"status\":\"ok\"}'|nc -l -p 8080 2>/dev/null;"
    "done"
)

print(f"PY_B64 len={len(PY_B64)} PERL_B64 len={len(PERL_B64)} CMD len={len(NC_CMD)}")
print()

# All deployments to update (legacy + korenet-prefixed)
ALL_DEPLOYS = [
    # Legacy (no prefix)
    'africa-dashboard', 'autoheal-monitoring', 'azureeventgrid-integration',
    'blockchainmonitor', 'blockchain-monitor-grpc', 'bonds', 'bridge-bsc-polygon',
    'bridge-tron-eth', 'carbon-credits', 'cardtokenvault', 'certifications',
    'community-projects-tax', 'crypto', 'cryptohostservice', 'devinai-integration',
    'diamond-certification', 'digitalbridge', 'email-service', 'escrow',
    'ethereum-node', 'flashloan', 'frontend', 'genesis-reconcile', 'gfv-tokens',
    'globalmesh', 'grafana-dashboard', 'green-bonds', 'gssc', 'hummingbird',
    'inspectorgadget-web', 'international-receptors', 'iot-rfid-tracking',
    'itt-dashboard', 'korebridge', 'koredex', 'koreexchange', 'korefleet',
    'koreglobal', 'koreguard', 'korehq', 'koreid', 'koremesh', 'korenation',
    'korenet-data', 'korenet', 'koreledger', 'kore-jpm-callback-unifier',
    # korenet-prefixed
    'korenet-africa-dashboard', 'korenet-autoheal-monitoring',
    'korenet-azureeventgrid-integration', 'korenet-blockchainmonitor',
    'korenet-blockchain-monitor-grpc', 'korenet-bonds', 'korenet-bridge-bsc-polygon',
    'korenet-bridge-tron-eth', 'korenet-carbon-credits', 'korenet-cardtokenvault',
    'korenet-certifications', 'korenet-community-projects-tax', 'korenet-crypto',
    'korenet-cryptohostservice', 'korenet-devinai-integration',
    'korenet-diamond-certification', 'korenet-digitalbridge', 'korenet-email-service',
    'korenet-escrow', 'korenet-ethereum-node', 'korenet-flashloan', 'korenet-frontend',
    'korenet-genesis-reconcile', 'korenet-gfv-tokens', 'korenet-globalmesh',
    'korenet-green-bonds', 'korenet-gssc', 'korenet-hummingbird',
    'korenet-inspectorgadget-web', 'korenet-international-receptors',
    'korenet-iot-rfid-tracking', 'korenet-itt-dashboard', 'korenet-korebridge',
    'korenet-koredex', 'korenet-koreexchange', 'korenet-korefleet',
    'korenet-koreglobal', 'korenet-koreguard', 'korenet-korehq', 'korenet-koreid',
    'korenet-koremesh', 'korenet-korenation', 'korenet-koreledger',
    'korenet-kore-jpm-callback-unifier', 'korenet-accounts-orchestrator',
    'korenet-accounts', 'korenet-grafana',
]

# Get all deployments
result = subprocess.run([KUBECTL, 'get', 'deploy', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
all_deploys = json.loads(result.stdout)['items']
deploy_map = {d['metadata']['name']: d for d in all_deploys}

fixed = 0
not_found = 0
skipped = 0

for deploy_name in ALL_DEPLOYS:
    if deploy_name not in deploy_map:
        not_found += 1
        continue
    
    deploy = deploy_map[deploy_name]
    containers = deploy.get('spec', {}).get('template', {}).get('spec', {}).get('containers', [])
    if not containers:
        continue
    
    c = containers[0]
    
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
        print(f"  FAIL: {deploy_name}: {r.stderr.strip()[:60]}")
        skipped += 1

print(f"\nFixed: {fixed} / Not found: {not_found} / Failed: {skipped}")
print("Done.")
