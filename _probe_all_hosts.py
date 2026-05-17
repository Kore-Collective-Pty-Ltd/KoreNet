"""
Probe all 53 korenet.cloud hosts and report HTTP status codes.
"""

import urllib.request
import urllib.error
import concurrent.futures
import ssl

HOSTS = [
    'accounts.korenet.cloud',
    'accounts-orchestrator.korenet.cloud',
    'accounts-orchestrator-grpc.korenet.cloud',
    'africa.korenet.cloud',
    'autoheal-monitoring.korenet.cloud',
    'azureeventgrid-integration.korenet.cloud',
    'blockchainmonitor.korenet.cloud',
    'blockchain-monitor-grpc.korenet.cloud',
    'bonds.korenet.cloud',
    'bridge-bsc-polygon.korenet.cloud',
    'bridge-tron-eth.korenet.cloud',
    'carbon-credits.korenet.cloud',
    'cardtokenvault.korenet.cloud',
    'certifications.korenet.cloud',
    'community-projects-tax.korenet.cloud',
    'crypto.korenet.cloud',
    'cryptohostservice.korenet.cloud',
    'devinai-integration.korenet.cloud',
    'diamond-certification.korenet.cloud',
    'digitalbridge.korenet.cloud',
    'email-service.korenet.cloud',
    'escrow.korenet.cloud',
    'ethereum-node.korenet.cloud',
    'flashloan.korenet.cloud',
    'frontend.korenet.cloud',
    'genesis-reconcile.korenet.cloud',
    'gfv-tokens.korenet.cloud',
    'globalmesh.korenet.cloud',
    'grafana.korenet.cloud',
    'green-bonds.korenet.cloud',
    'gssc.korenet.cloud',
    'gssc-grpc.korenet.cloud',
    'hummingbird.korenet.cloud',
    'inspectorgadget-web.korenet.cloud',
    'international-receptors.korenet.cloud',
    'iot-rfid-tracking.korenet.cloud',
    'itt-dashboard.korenet.cloud',
    'jpm-callback.korenet.cloud',
    'korebridge.korenet.cloud',
    'koredex.korenet.cloud',
    'koreexchange.korenet.cloud',
    'korefleet.korenet.cloud',
    'koreglobal-grpc.korenet.cloud',
    'koreguard.korenet.cloud',
    'korehq-backend.korenet.cloud',
    'koreid.korenet.cloud',
    'koremesh.korenet.cloud',
    'korenation.korenet.cloud',
    'korenet.data.korenet.cloud',
    'korenet.korenet.cloud',
    'ledger.korenet.cloud',
    'stability.korenet.cloud',
    'stability-grpc.korenet.cloud',
]

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def probe(host):
    url = f'https://{host}/'
    try:
        req = urllib.request.Request(url, headers={'Host': host})
        with urllib.request.urlopen(req, timeout=8, context=ctx) as r:
            return host, r.status, None
    except urllib.error.HTTPError as e:
        return host, e.code, None
    except Exception as e:
        return host, 0, str(e)[:50]

results = []
with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
    futs = {ex.submit(probe, h): h for h in HOSTS}
    for f in concurrent.futures.as_completed(futs):
        results.append(f.result())

results.sort(key=lambda x: x[0])

ok = sum(1 for r in results if r[1] == 200)
err502 = sum(1 for r in results if r[1] == 502)
other = len(results) - ok - err502

print(f"\n{'='*60}")
print(f"RESULTS: {ok}/53 OK | {err502} 502s | {other} other")
print(f"{'='*60}")

for host, code, err in results:
    status = 'OK ' if code == 200 else ('502' if code == 502 else f'{code}')
    msg = f' [{err}]' if err else ''
    print(f"  {status}  {host}{msg}")
