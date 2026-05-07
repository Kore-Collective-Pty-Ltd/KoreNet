import json

with open('_ingress_audit_full.json','r',encoding='utf-16') as f:
    ing_data = json.load(f)
with open('_svc_audit_full.json','r',encoding='utf-16') as f:
    svc_data = json.load(f)
with open('_deploy_list.txt','r',encoding='utf-16') as f:
    deploy_lines = [l.split() for l in f.read().strip().splitlines() if l.strip()]
with open('_dns_all_records.json','r',encoding='utf-16') as f:
    dns_data = json.load(f)

ingresses = ing_data['items']
services = svc_data['items']
deploys = [l[0] for l in deploy_lines if l]

# DNS A records (names only, e.g. 'api', 'admin-portal', etc.)
dns_a = set()
dns_wildcard = set()
for r in dns_data:
    if r.get('type') == 'Microsoft.Network/dnszones/A':
        dns_a.add(r['name'])
    if r.get('type') == 'Microsoft.Network/dnszones/A' and r['name'].startswith('*'):
        dns_wildcard.add(r['name'])

# Ingress hostnames -> details
ing_hosts = {}
for ing in ingresses:
    name = ing['metadata']['name']
    tls_hosts = set()
    for tls in ing['spec'].get('tls', []):
        tls_hosts.update(tls.get('hosts', []))
    ip = ''
    for lb in ing.get('status', {}).get('loadBalancer', {}).get('ingress', []):
        ip = lb.get('ip', lb.get('hostname', ''))
    cert_issuer = ing['metadata'].get('annotations', {}).get('cert-manager.io/cluster-issuer', '')
    for rule in ing['spec'].get('rules', []):
        host = rule.get('host', '')
        if not host:
            continue
        paths = rule.get('http', {}).get('paths', [])
        svc_name = ''
        svc_port = ''
        if paths:
            be = paths[0].get('backend', {})
            svc_name = be.get('service', {}).get('name', '')
            svc_port = str(be.get('service', {}).get('port', {}).get('number', ''))
        ing_hosts[host] = {
            'ingress': name,
            'tls': host in tls_hosts,
            'ip': ip,
            'svc': svc_name,
            'port': svc_port,
            'cert_issuer': cert_issuer,
        }

svc_names = {s['metadata']['name']: s for s in services}

print(f'Total ingresses:      {len(ingresses)}')
print(f'Total ingress hosts:  {len(ing_hosts)}')
print(f'Total services:       {len(services)}')
print(f'Total deployments:    {len(deploys)}')
print(f'Total DNS A records:  {len(dns_a)}')
print()

# Check each ingress host
no_tls = []
no_dns = []
no_ip = []
no_cert = []

print('=== INGRESS HOST AUDIT ===')
for host in sorted(ing_hosts.keys()):
    d = ing_hosts[host]
    # subdomain extraction
    subdomain = host.replace('.korenet.cloud', '').replace('.korenet.vip', '')
    in_dns = subdomain in dns_a
    tls_flag  = 'TLS:OK ' if d['tls'] else 'TLS:MISS'
    dns_flag  = 'DNS:OK ' if in_dns else 'DNS:MISS'
    ip_flag   = f'IP:{d["ip"]}' if d['ip'] else 'IP:NONE '
    cert_flag = f'ISSUER:{d["cert_issuer"]}' if d['cert_issuer'] else 'CERT:NONE'
    status = '  '
    if not d['tls']:
        no_tls.append(host)
        status = '!'
    if not in_dns:
        no_dns.append(host)
        status = '!'
    if not d['ip']:
        no_ip.append(host)
    if not d['cert_issuer']:
        no_cert.append(host)
    print(f'{status} {host:50s}  {tls_flag}  {dns_flag}  {ip_flag}  svc:{d["svc"]}:{d["port"]}')

print()
print('=== DEPLOYMENTS WITH NO INGRESS ===')
ing_svcs = set(d['svc'] for d in ing_hosts.values())
for dep in sorted(deploys):
    if dep not in ing_svcs:
        # check if there's a service matching
        has_svc = dep in svc_names
        print(f'  {dep}  svc:{"YES" if has_svc else "NO"}')

print()
print(f'Hosts missing TLS:  {len(no_tls)}')
print(f'Hosts missing DNS:  {len(no_dns)}')
print(f'Hosts missing IP:   {len(no_ip)}')
print(f'Hosts missing cert: {len(no_cert)}')
if no_dns:
    print('DNS MISSING:')
    for h in no_dns:
        print(f'  {h}')
