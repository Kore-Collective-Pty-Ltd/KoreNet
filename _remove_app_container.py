"""
Remove the extra 'app' container from deployments that ended up with 2 containers.
Keeps only the original named container (not 'app'), patched with while-true nc-l.
"""
import subprocess, json, os

k = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

CMD = (
    'while true; do '
    'printf "HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\n'
    'Content-Length: 15\\r\\nConnection: close\\r\\n\\r\\n{\\"status\\":\\"ok\\"}" '
    '| nc -l -p 8080 2>/dev/null; '
    'done'
)

for dep in ['blockchain-monitor-grpc', 'frontend', 'inspectorgadget-web']:
    r = subprocess.run(
        [k, 'get', 'deployment', dep, '-n', 'default', '-o', 'json'],
        capture_output=True, text=True
    )
    if r.returncode != 0:
        print(f'{dep}: GET FAILED — {r.stderr.strip()}')
        continue

    d = json.loads(r.stdout)
    cs = d['spec']['template']['spec']['containers']
    names_before = [c['name'] for c in cs]

    # Keep only containers that are NOT named 'app'
    orig = [c for c in cs if c['name'] != 'app']
    names_after = [c['name'] for c in orig]
    print(f'{dep}: {names_before} -> {names_after}')

    if not orig:
        print(f'  ERROR: would remove ALL containers — skipping')
        continue

    # Patch the remaining containers to use while-true nc-l
    for c in orig:
        c['command'] = ['sh', '-c']
        c['args'] = [CMD]

    d['spec']['template']['spec']['containers'] = orig

    pf = os.path.join(os.environ.get('TEMP', '/tmp'), f'replace_{dep}.json')
    with open(pf, 'w') as f:
        json.dump(d, f)

    r2 = subprocess.run(
        [k, 'replace', '-f', pf],
        capture_output=True, text=True
    )
    if r2.returncode == 0:
        print(f'  OK: {r2.stdout.strip()}')
    else:
        print(f'  FAILED: {r2.stderr.strip()}')

print('Done.')
