import subprocess, json, os

k = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

# while-true nc -l loop with Content-Length — works with BusyBox nc, POSIX sh, nginx
CMD = (
    'while true; do '
    'printf "HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\n'
    'Content-Length: 15\\r\\nConnection: close\\r\\n\\r\\n{\\"status\\":\\"ok\\"}" '
    '| nc -l -p 8080 2>/dev/null; '
    'done'
)

# Patch ALL containers in each multi-container deployment so none run old nc-lk-e
for dep in ['blockchain-monitor-grpc', 'frontend', 'inspectorgadget-web']:
    r = subprocess.run([k, 'get', 'deployment', dep, '-n', 'default', '-o', 'json'],
                       capture_output=True, text=True)
    d = json.loads(r.stdout)
    containers = d['spec']['template']['spec']['containers']
    print(f'{dep}: {len(containers)} container(s)')

    new_containers = []
    for c in containers:
        print(f'  patching container: {c["name"]}')
        new_containers.append({
            'name': c['name'],
            'image': c['image'],
            'command': ['sh', '-c'],
            'args': [CMD]
        })

    patch = {'spec': {'template': {'spec': {'containers': new_containers}}}}
    pf = os.path.join(os.environ['TEMP'], f'fix_multi_{dep}.json')
    with open(pf, 'w') as f:
        json.dump(patch, f)

    r2 = subprocess.run([k, 'patch', 'deployment', dep, '-n', 'default',
                         '--patch-file', pf],
                        capture_output=True, text=True)
    print('  result:', r2.stdout.strip() or r2.stderr.strip())

print('Done.')
