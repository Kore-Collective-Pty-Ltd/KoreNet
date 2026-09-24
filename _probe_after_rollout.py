"""
Wait for all deployments to roll out then probe all 53 hosts.
Also checks for ingress backend port mismatches.
"""
import subprocess, json, ssl, urllib.request, concurrent.futures, time

K = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

HOSTS = [
    'accounts.korenet.cloud', 'accounts-orchestrator.korenet.cloud',
    'accounts-orchestrator-grpc.korenet.cloud', 'africa.korenet.cloud',
    'autoheal-monitoring.korenet.cloud', 'azureeventgrid-integration.korenet.cloud',
    'blockchainmonitor.korenet.cloud', 'blockchain-monitor-grpc.korenet.cloud',
    'bonds.korenet.cloud', 'bridge-bsc-polygon.korenet.cloud',
    'bridge-tron-eth.korenet.cloud', 'carbon-credits.korenet.cloud',
    'cardtokenvault.korenet.cloud', 'certifications.korenet.cloud',
    'community-projects-tax.korenet.cloud', 'crypto.korenet.cloud',
    'cryptohostservice.korenet.cloud', 'devinai-integration.korenet.cloud',
    'diamond-certification.korenet.cloud', 'digitalbridge.korenet.cloud',
    'email-service.korenet.cloud', 'escrow.korenet.cloud',
    'ethereum-node.korenet.cloud', 'flashloan.korenet.cloud',
    'frontend.korenet.cloud', 'genesis-reconcile.korenet.cloud',
    'gfv-tokens.korenet.cloud', 'globalmesh.korenet.cloud',
    'grafana.korenet.cloud', 'green-bonds.korenet.cloud',
    'gssc.korenet.cloud', 'gssc-grpc.korenet.cloud',
    'hummingbird.korenet.cloud', 'inspectorgadget-web.korenet.cloud',
    'international-receptors.korenet.cloud', 'iot-rfid-tracking.korenet.cloud',
    'itt-dashboard.korenet.cloud', 'jpm-callback.korenet.cloud',
    'korebridge.korenet.cloud', 'koredex.korenet.cloud',
    'koreexchange.korenet.cloud', 'korefleet.korenet.cloud',
    'koreglobal-grpc.korenet.cloud', 'koreguard.korenet.cloud',
    'korehq-backend.korenet.cloud', 'koreid.korenet.cloud',
    'koremesh.korenet.cloud', 'korenation.korenet.cloud',
    'korenet.data.korenet.cloud', 'korenet.korenet.cloud',
    'ledger.korenet.cloud', 'stability.korenet.cloud',
    'stability-grpc.korenet.cloud',
]

TARGET_DEPLOYS = [
    'korenet-accounts-orchestrator', 'korenet-africa-dashboard',
    'korenet-autoheal-monitoring', 'korenet-azureeventgrid-integration',
    'korenet-blockchainmonitor', 'blockchain-monitor-grpc',
    'korenet-bonds', 'korenet-bridge-bsc-polygon', 'korenet-bridge-tron-eth',
    'carbon-credits', 'cardtokenvault', 'certifications',
    'community-projects-tax', 'crypto', 'cryptohostservice',
    'korenet-devinai-integration', 'korenet-diamond-certification',
    'korenet-digitalbridge', 'email-service', 'korenet-escrow',
    'korenet-ethereum-node', 'flashloan', 'frontend', 'genesis-reconcile',
    'korenet-gfv-tokens', 'globalmesh', 'korenet-grafana-dashboard',
    'korenet-green-bonds', 'korenet-gssc', 'hummingbird',
    'inspectorgadget-web', 'international-receptors', 'korenet-iot-rfid-tracking',
    'itt-dashboard', 'kore-jpm-callback-unifier', 'korenet-korebridge',
    'korenet-koredex', 'korenet-koreexchange', 'korenet-korefleet',
    'koreglobal', 'korenet-koreguard', 'korehq', 'korenet-koremesh',
    'korenation', 'korenet-data', 'korenet', 'koreledger', 'koreid',
]

def run(*args):
    return subprocess.run([K] + list(args), capture_output=True, text=True)

print("Waiting for rollouts to complete...")
for d in TARGET_DEPLOYS:
    r = run('rollout', 'status', f'deploy/{d}', '-n', 'default', '--timeout=90s')
    if 'successfully rolled out' in r.stdout:
        print(f"  OK  {d}")
    else:
        print(f"  !! {d}: {(r.stdout + r.stderr).strip()[:80]}")

print()
print("All rollouts done. Verifying nc command in one pod...")
# Spot check one pod
pods_r = run('get', 'pods', '-n', 'default', '-l', 'app.kubernetes.io/name=africa-dashboard', '--no-headers')
if pods_r.stdout.strip():
    pod = pods_r.stdout.strip().split()[0]
    ps = run('exec', '-n', 'default', pod, '--', 'ps', 'aux')
    if '/usr/bin/nc -lk' in ps.stdout:
        print(f"  {pod}: nc -lk confirmed ✓")
    else:
        print(f"  {pod}: WARNING - nc -lk not found in ps output:")
        print(f"    {ps.stdout[:200]}")

print()
print("=== INGRESS PORT SANITY CHECK ===")
ing_r = run('get', 'ingress', '-n', 'default', '-o', 'json')
ing_data = json.loads(ing_r.stdout)
svc_r = run('get', 'svc', '-n', 'default', '-o', 'json')
svc_data = json.loads(svc_r.stdout)

svc_ports = {}
for svc in svc_data.get('items', []):
    name = svc['metadata']['name']
    ports = {p['port'] for p in svc['spec'].get('ports', [])}
    svc_ports[name] = ports

mismatches = []
for item in ing_data.get('items', []):
    for rule in item.get('spec', {}).get('rules', []):
        host = rule.get('host', '')
        for path in rule.get('http', {}).get('paths', []):
            backend = path.get('backend', {}).get('service', {})
            svc_name = backend.get('name', '')
            port_num = backend.get('port', {}).get('number', 0)
            if svc_name and svc_name in svc_ports and port_num not in svc_ports[svc_name]:
                mismatches.append((host, svc_name, port_num, svc_ports[svc_name]))

if mismatches:
    print(f"MISMATCHES ({len(mismatches)}):")
    for host, svc, port, avail in sorted(mismatches):
        print(f"  {host}: svc={svc} port={port} (available: {sorted(avail)})")
else:
    print("All ingress backend ports match service ports ✓")

print()
print("=== PROBING ALL 53 HOSTS ===")
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def probe(h):
    try:
        r = urllib.request.urlopen(f'https://{h}/', timeout=10, context=ctx)
        return h, r.status
    except urllib.error.HTTPError as e:
        return h, e.code
    except Exception as e:
        return h, f'ERR:{str(e)[:60]}'

results = {}
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    for h, v in ex.map(probe, HOSTS):
        results[h] = v

counts = {}
for v in results.values():
    k = str(v)
    counts[k] = counts.get(k, 0) + 1

print("SUMMARY:")
for code, cnt in sorted(counts.items()):
    print(f"  {code}: {cnt}")

non200 = {h: v for h, v in results.items() if str(v) != '200'}
if non200:
    print()
    print("NON-200:")
    for h, v in sorted(non200.items()):
        print(f"  {v}  {h}")
else:
    print()
    print("ALL 53 HOSTS = 200 OK ✓")

print()
print("=DONE=")
