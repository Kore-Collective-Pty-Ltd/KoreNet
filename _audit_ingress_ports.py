"""
Audit all ingresses across all namespaces.
For each ingress backend → check service exists → check service port exists →
check targetPort → check that endpoint pods exist.
Reports mismatches, missing services, and no-endpoint situations.
"""
import subprocess, json, sys

k = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

def kget(resource, ns=None, extra=None):
    cmd = [k, 'get', resource, '-o', 'json']
    if ns:
        cmd += ['-n', ns]
    else:
        cmd += ['--all-namespaces']
    if extra:
        cmd += extra
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return json.loads(r.stdout)

print("Loading ingresses...")
ings = kget('ingress')
if not ings:
    print("ERROR: could not load ingresses"); sys.exit(1)

print("Loading services...")
svcs = kget('service')
if not svcs:
    print("ERROR: could not load services"); sys.exit(1)

print("Loading endpoints...")
eps = kget('endpoints')
if not eps:
    print("ERROR: could not load endpoints"); sys.exit(1)

# Index services by ns/name
svc_idx = {}
for s in svcs['items']:
    key = (s['metadata']['namespace'], s['metadata']['name'])
    svc_idx[key] = s

# Index endpoints by ns/name
ep_idx = {}
for e in eps['items']:
    key = (e['metadata']['namespace'], e['metadata']['name'])
    ep_idx[key] = e

issues = []
ok_count = 0

for ing in ings['items']:
    ns = ing['metadata']['namespace']
    ing_name = ing['metadata']['name']
    anns = ing['metadata'].get('annotations', {})
    backend_proto = anns.get('nginx.ingress.kubernetes.io/backend-protocol', 'HTTP')

    for rule in ing.get('spec', {}).get('rules', []):
        host = rule.get('host', '<no-host>')
        for path in rule.get('http', {}).get('paths', []):
            backend = path.get('backend', {})
            svc_ref = backend.get('service', {})
            svc_name = svc_ref.get('name', '')
            svc_port_num = svc_ref.get('port', {}).get('number')
            svc_port_name = svc_ref.get('port', {}).get('name')

            if not svc_name:
                continue

            svc_key = (ns, svc_name)
            svc = svc_idx.get(svc_key)
            if not svc:
                issues.append({
                    'severity': 'CRITICAL',
                    'ns': ns, 'ingress': ing_name, 'host': host,
                    'issue': f'Service {svc_name!r} NOT FOUND in ns={ns}',
                    'backend_proto': backend_proto,
                })
                continue

            # Find matching service port
            svc_ports = svc['spec'].get('ports', [])
            matched_port = None
            for p in svc_ports:
                if svc_port_num and p.get('port') == svc_port_num:
                    matched_port = p; break
                if svc_port_name and p.get('name') == svc_port_name:
                    matched_port = p; break

            if not matched_port:
                issues.append({
                    'severity': 'HIGH',
                    'ns': ns, 'ingress': ing_name, 'host': host,
                    'issue': (f'Ingress references port {svc_port_num or svc_port_name!r} '
                              f'on svc={svc_name} but service has ports: '
                              f'{[p.get("port") for p in svc_ports]}'),
                    'backend_proto': backend_proto,
                })
                continue

            target_port = matched_port.get('targetPort')

            # Check endpoints
            ep = ep_idx.get(svc_key)
            if not ep:
                issues.append({
                    'severity': 'HIGH',
                    'ns': ns, 'ingress': ing_name, 'host': host,
                    'issue': f'No Endpoints object for svc={svc_name}',
                    'backend_proto': backend_proto,
                })
                continue

            subsets = ep.get('subsets', [])
            if not subsets:
                issues.append({
                    'severity': 'MEDIUM',
                    'ns': ns, 'ingress': ing_name, 'host': host,
                    'issue': f'Endpoints for svc={svc_name} has NO ready addresses (no pods selected)',
                    'backend_proto': backend_proto,
                })
                continue

            # Check that endpoint port matches targetPort
            ep_ports = []
            for s in subsets:
                ep_ports.extend([p.get('port') for p in s.get('ports', [])])

            if target_port and ep_ports and str(target_port) not in [str(p) for p in ep_ports]:
                issues.append({
                    'severity': 'MEDIUM',
                    'ns': ns, 'ingress': ing_name, 'host': host,
                    'issue': (f'svc={svc_name} targetPort={target_port} but endpoint ports={ep_ports}'),
                    'backend_proto': backend_proto,
                })
                continue

            ok_count += 1

# Print results
print(f"\n{'='*70}")
print(f"INGRESS PORT AUDIT RESULTS")
print(f"{'='*70}")
print(f"OK: {ok_count} | Issues: {len(issues)}")
print()

for sev in ['CRITICAL', 'HIGH', 'MEDIUM']:
    sev_issues = [i for i in issues if i['severity'] == sev]
    if not sev_issues:
        continue
    print(f"--- {sev} ({len(sev_issues)}) ---")
    for i in sev_issues:
        print(f"  [{i['ns']}] {i['ingress']} ({i['host']})")
        print(f"    proto={i['backend_proto']} | {i['issue']}")
    print()

print("Done.")
