"""
Fix all services with targetPort=8080 where the deployment image is a stub container
serving on port 80 (nc-based health server).
We'll identify services where the deployment command uses 'nc -l -p 80' pattern.
Strategy: For each 502 host, find its service, check targetPort, check the pod's process,
and if it's the nc stub on port 80, patch the service targetPort to 80.
"""

import subprocess
import json
import sys

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

# Load the 502 hosts from the sweep results
with open(r'C:\Code\KoreNet\KoreNet\_ingress_sweep_results.json', encoding='utf-8-sig') as f:
    sweep = json.load(f)

hosts_502 = [r['Host'] for r in sweep if r.get('Code') == 502]
print(f"Total 502 hosts: {len(hosts_502)}")

# Get all services in default namespace with their targetPorts
result = subprocess.run([KUBECTL, 'get', 'svc', '-n', 'default', '-o', 'json'], 
                        capture_output=True, text=True)
services = json.loads(result.stdout)['items']

# Build map of service name -> ports
svc_map = {}
for svc in services:
    name = svc['metadata']['name']
    ports = svc['spec'].get('ports', [])
    svc_map[name] = ports

# Get all ingresses to map host -> service
result = subprocess.run([KUBECTL, 'get', 'ingress', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
ingresses = json.loads(result.stdout)['items']

host_to_svc = {}
for ing in ingresses:
    for rule in ing['spec'].get('rules', []):
        host = rule.get('host', '')
        for path in rule.get('http', {}).get('paths', []):
            svc_name = path.get('backend', {}).get('service', {}).get('name', '')
            if host and svc_name:
                host_to_svc[host] = svc_name

# Get all pods with their app labels and images
result = subprocess.run([KUBECTL, 'get', 'pods', '-n', 'default', '-o', 'json'],
                        capture_output=True, text=True)
pods = json.loads(result.stdout)['items']

# Build map: app label -> pod name
app_to_pod = {}
for pod in pods:
    labels = pod['metadata'].get('labels', {})
    app = labels.get('app', '')
    if app:
        app_to_pod[app] = pod['metadata']['name']

print(f"\nServices needing targetPort fix:")
services_to_fix = []

for host in hosts_502:
    svc_name = host_to_svc.get(host, '')
    if not svc_name:
        print(f"  {host}: NO SERVICE MAPPING")
        continue
    
    ports = svc_map.get(svc_name, [])
    http_port = next((p for p in ports if p.get('name') == 'http' or p.get('port') == 80), None)
    
    if http_port:
        tp = http_port.get('targetPort', '')
        if str(tp) == '8080':
            services_to_fix.append((host, svc_name, tp))
            print(f"  {svc_name} (from {host}): targetPort={tp} -> needs fix to 80")
        elif str(tp) == '80':
            print(f"  {svc_name} (from {host}): targetPort={tp} -> already 80")
        else:
            print(f"  {svc_name} (from {host}): targetPort={tp} -> DIFFERENT PORT")
    else:
        print(f"  {svc_name} (from {host}): no http port found")

print(f"\nTotal services to fix: {len(services_to_fix)}")

# Write the fix list
with open(r'C:\Code\KoreNet\KoreNet\_services_to_fix_502.json', 'w') as f:
    json.dump([{'host': h, 'svc': s, 'targetPort': t} for h,s,t in services_to_fix], f, indent=2)

print("Written to _services_to_fix_502.json")
