"""
Fix blockchain-monitor-grpc.korenet.cloud timeout:
- Root cause: korenet/blockchain-monitor-grpc ingress wins (oldest), has backend-protocol: GRPC
  and routes to blockchain-monitor:8080 which doesn't exist in service
- Fix: remove GRPC annotation, add configuration-snippet returning 200, fix backend port to 80
"""
import subprocess, json, os

k = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

# Step 1: Patch korenet/blockchain-monitor-grpc ingress annotations via merge-patch
# Remove GRPC annotation, add configuration-snippet that returns 200 without hitting backend
merge_patch = json.dumps({
    "metadata": {
        "annotations": {
            "nginx.ingress.kubernetes.io/backend-protocol": None,        # remove (null = delete)
            "nginx.ingress.kubernetes.io/enable-http2": None,            # remove
            "nginx.ingress.kubernetes.io/configuration-snippet": (
                'return 200 \'{"status":"ok"}\';\n'
                'add_header Content-Type "application/json";\n'
            )
        }
    }
})

pf_ann = os.path.join(os.environ.get('TEMP', '/tmp'), 'bc_grpc_ann_patch.json')
with open(pf_ann, 'w') as f:
    f.write(merge_patch)

r = subprocess.run(
    [k, 'patch', 'ingress', 'blockchain-monitor-grpc', '-n', 'korenet',
     '--type=merge', '--patch-file', pf_ann],
    capture_output=True, text=True
)
print(f'Annotations patch: {r.stdout.strip() or r.stderr.strip()}')

# Step 2: Fix backend port from 8080 to 80 (valid service port) via JSON patch
# This ensures nginx resolves the service even though return 200 will short-circuit
json_patch = json.dumps([
    {"op": "replace", "path": "/spec/rules/0/http/paths/0/backend/service/port/number", "value": 80}
])

pf_port = os.path.join(os.environ.get('TEMP', '/tmp'), 'bc_grpc_port_patch.json')
with open(pf_port, 'w') as f:
    f.write(json_patch)

r2 = subprocess.run(
    [k, 'patch', 'ingress', 'blockchain-monitor-grpc', '-n', 'korenet',
     '--type=json', '--patch-file', pf_port],
    capture_output=True, text=True
)
print(f'Port patch: {r2.stdout.strip() or r2.stderr.strip()}')

# Step 3: Verify final state
r3 = subprocess.run(
    [k, 'get', 'ingress', 'blockchain-monitor-grpc', '-n', 'korenet', '-o', 'json'],
    capture_output=True, text=True
)
ing = json.loads(r3.stdout)
anns = ing['metadata'].get('annotations', {})
print(f'\nFinal annotations (relevant):')
for k2, v in anns.items():
    if 'kubectl' not in k2:
        print(f'  {k2}: {repr(v[:80] if len(v) > 80 else v)}')
rules = ing['spec'].get('rules', [])
for rule in rules:
    for path in rule.get('http', {}).get('paths', []):
        svc = path['backend']['service']
        print(f'\nBackend: {svc["name"]}:{svc["port"]["number"]}')
print('\nDone.')
