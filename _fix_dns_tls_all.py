"""
Full DNS + TLS remediation script for KoreNet.
1. Identifies all ingress hosts missing DNS A records (non-wildcard-covered)
2. Identifies all ingresses missing TLS
3. Generates az CLI commands for DNS adds
4. Patches TLS-missing ingresses via kubectl
"""
import json, subprocess, sys, re

INGRESS_IP     = "172.191.98.135"
ZONE           = "korenet.cloud"
RG             = "korenetprod"
CLUSTER_ISSUER = "letsencrypt-prod"
TLS_SECRET     = "wildcard-korenet-cloud-tls"
KUBECTL        = r"C:\Users\BryanMaiden\kubectl.exe"
AZ             = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

with open('_ingress_audit_full.json', 'r', encoding='utf-16') as f:
    ing_data = json.load(f)
with open('_dns_all_records.json', 'r', encoding='utf-16') as f:
    dns_data = json.load(f)

ingresses = ing_data['items']

# Build existing DNS A record set
dns_a = set()
for r in dns_data:
    if r.get('type') == 'Microsoft.Network/dnszones/A':
        dns_a.add(r['name'])

print(f"[INFO] Existing DNS A records: {len(dns_a)}")

# Process every ingress
tls_missing  = []  # (ingress_name, host, current_spec)
dns_missing  = []  # (subdomain, host, ip)
already_ok   = []

for ing in ingresses:
    name = ing['metadata']['name']
    ann  = ing['metadata'].get('annotations', {})
    tls_list = ing['spec'].get('tls', [])
    tls_host_set = set()
    for t in tls_list:
        tls_host_set.update(t.get('hosts', []))

    ip = ''
    for lb in ing.get('status', {}).get('loadBalancer', {}).get('ingress', []):
        ip = lb.get('ip', lb.get('hostname', ''))

    for rule in ing['spec'].get('rules', []):
        host = rule.get('host', '')
        if not host:
            continue

        # DNS check
        if host.endswith(f'.{ZONE}'):
            subdomain = host[: -len(f'.{ZONE}')]
            # wildcard *.korenet.cloud covers single-level only
            is_multi_level = '.' in subdomain
            covered_by_wildcard = not is_multi_level
            in_dns = subdomain in dns_a
            if not in_dns and not covered_by_wildcard:
                dns_missing.append((subdomain, host, ip or INGRESS_IP))
            elif not in_dns and covered_by_wildcard:
                pass  # covered by wildcard
        else:
            # non-korenet.cloud host (korenet.vip, korecollective etc.)
            subdomain = host
            in_dns = host in dns_a
            if not in_dns:
                dns_missing.append((subdomain, host, ip or INGRESS_IP))

        # TLS check
        if host not in tls_host_set:
            tls_missing.append((name, host, rule))

print(f"[INFO] Ingresses with TLS missing: {len(tls_missing)}")
print(f"[INFO] Hosts needing explicit DNS A record: {len(dns_missing)}")
print()

# ─── 1. ADD MISSING DNS A RECORDS ────────────────────────────────────────────
print("=" * 70)
print("STEP 1: Adding missing DNS A records to Azure DNS")
print("=" * 70)

dns_added = 0
dns_failed = 0
for subdomain, host, ip in sorted(set((d[0], d[1], d[2]) for d in dns_missing)):
    print(f"  Adding {host} -> {ip} ...", end=' ', flush=True)
    # For korenet.cloud subdomains
    if host.endswith(f'.{ZONE}'):
        result = subprocess.run(
            [AZ, 'network', 'dns', 'record-set', 'a', 'add-record',
             '-g', RG, '-z', ZONE, '-n', subdomain, '-a', ip, '--ttl', '3600'],
            capture_output=True, text=True
        )
    else:
        # Different zone — skip (korenet.vip handled separately, korecollective.co.za not our zone)
        print(f"SKIP (external zone)")
        continue
    if result.returncode == 0:
        print("OK")
        dns_added += 1
    else:
        err = result.stderr.strip()[:120]
        print(f"FAIL: {err}")
        dns_failed += 1

print(f"\n  DNS: {dns_added} added, {dns_failed} failed")
print()

# ─── 2. Add korenet.vip root A record ────────────────────────────────────────
print("=" * 70)
print("STEP 2: Ensure korenet.vip root A record")
print("=" * 70)

# Check korenet.vip zone
result = subprocess.run(
    [AZ, 'network', 'dns', 'zone', 'list', '--query',
     "[?name=='korenet.vip'].resourceGroup", '-o', 'tsv'],
    capture_output=True, text=True
)
vip_rg = result.stdout.strip()
if vip_rg:
    print(f"  korenet.vip zone in RG: {vip_rg}")
    result2 = subprocess.run(
        [AZ, 'network', 'dns', 'record-set', 'a', 'show',
         '-g', vip_rg, '-z', 'korenet.vip', '-n', '@'],
        capture_output=True, text=True
    )
    if result2.returncode == 0:
        data = json.loads(result2.stdout)
        ips = [r['ipv4Address'] for r in data.get('ARecords', [])]
        print(f"  korenet.vip @ → {ips}  (already exists)")
    else:
        print(f"  Adding korenet.vip @ → {INGRESS_IP} ...")
        r3 = subprocess.run(
            [AZ, 'network', 'dns', 'record-set', 'a', 'add-record',
             '-g', vip_rg, '-z', 'korenet.vip', '-n', '@', '-a', INGRESS_IP, '--ttl', '3600'],
            capture_output=True, text=True
        )
        print("OK" if r3.returncode == 0 else f"FAIL: {r3.stderr.strip()[:120]}")
else:
    print("  korenet.vip zone not found in Azure DNS — skipping")

print()

# ─── 3. PATCH TLS-MISSING INGRESSES ─────────────────────────────────────────
print("=" * 70)
print("STEP 3: Patching TLS-missing ingresses")
print("=" * 70)

# Group by ingress name
ing_to_fix = {}
for (ing_name, host, rule) in tls_missing:
    if ing_name not in ing_to_fix:
        ing_to_fix[ing_name] = []
    ing_to_fix[ing_name].append(host)

tls_fixed   = 0
tls_skipped = 0

for ing_name, hosts in sorted(ing_to_fix.items()):
    # Fetch current ingress
    result = subprocess.run(
        [KUBECTL, 'get', 'ingress', ing_name, '-n', 'default', '-o', 'json'],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"  {ing_name}: FETCH FAIL")
        tls_skipped += 1
        continue

    ing = json.loads(result.stdout)
    ann = ing['metadata'].get('annotations', {})
    spec = ing['spec']

    existing_tls = spec.get('tls', [])
    existing_tls_hosts = set()
    for t in existing_tls:
        existing_tls_hosts.update(t.get('hosts', []))

    new_hosts_to_add = [h for h in hosts if h not in existing_tls_hosts]
    if not new_hosts_to_add:
        tls_skipped += 1
        continue

    # Filter to korenet.cloud / korenet.vip hosts only for our wildcard cert
    our_hosts = [h for h in new_hosts_to_add
                 if h.endswith('.korenet.cloud') or h.endswith('.korenet.vip') or h == 'korenet.vip']

    if not our_hosts:
        print(f"  {ing_name}: no fixable hosts (external domain) — skip")
        tls_skipped += 1
        continue

    print(f"  Patching {ing_name}: adding TLS for {our_hosts} ...", end=' ', flush=True)

    # Build patch - add TLS entries and ensure annotations
    new_tls_entry = {
        "hosts": our_hosts,
        "secretName": TLS_SECRET
    }
    new_tls = existing_tls + [new_tls_entry]

    # Ensure annotations
    patch_ann = {
        "cert-manager.io/cluster-issuer": CLUSTER_ISSUER,
        "nginx.ingress.kubernetes.io/force-ssl-redirect": "true",
        "nginx.ingress.kubernetes.io/ssl-redirect": "true"
    }

    patch = {
        "metadata": {"annotations": patch_ann},
        "spec": {"tls": new_tls}
    }

    result2 = subprocess.run(
        [KUBECTL, 'patch', 'ingress', ing_name, '-n', 'default',
         '--type', 'merge', '-p', json.dumps(patch)],
        capture_output=True, text=True
    )
    if result2.returncode == 0:
        print("OK")
        tls_fixed += 1
    else:
        print(f"FAIL: {result2.stderr.strip()[:120]}")
        tls_skipped += 1

print(f"\n  TLS: {tls_fixed} patched, {tls_skipped} skipped/failed")
print()

print("=" * 70)
print("REMEDIATION COMPLETE")
print(f"  DNS records added: {dns_added}")
print(f"  Ingresses TLS-patched: {tls_fixed}")
print("=" * 70)
