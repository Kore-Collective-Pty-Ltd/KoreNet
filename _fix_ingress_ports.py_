"""
Fix HIGH-severity ingress port mismatches identified by audit.
Each entry: (namespace, ingress_name, old_svc_port, new_svc_port, optional_svc_name_filter)
"""
import subprocess, json, os

k = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

# (ns, ingress_name, svc_name_filter, wrong_port, correct_port)
FIXES = [
    # default/koreglobal: references port 8081 but service has [80, 50051]
    ('default',         'koreglobal',                                        'koreglobal',                                     8081, 80),
    # korenetprod/korenet-treasury: references 8080 but service has [80, 50051]
    ('korenetprod',     'korenet-treasury',                                  'korenet-treasury',                               8080, 80),
    # universal-core/universal-core-ingress: references 8545 but service has [8080, 50051, 9090]
    ('universal-core',  'universal-core-ingress',                            'universal-core',                                 8545, 8080),
    # korenet/korechain-besu: references 8080 but service has [8545, 8546, ...]
    ('korenet',         'korechain-besu',                                    'korechain-besu',                                 8080, 8545),
    # korenet/korenet-akskoreneet-korebtc-node: references 8080 but service has [38332, 38333]
    ('korenet',         'korenet-akskoreneet-korebtc-node',                  'korenet-akskoreneet-korebtc-node',               8080, 38332),
    # korenet/korenet-akskoreneet-korechain-blockscout: backend references 8080 but service has [4000]
    ('korenet',         'korenet-akskoreneet-korechain-blockscout',          'korenet-akskoreneet-korechain-blockscout-backend', 8080, 4000),
    # korenet/korenet-akskoreneet-korechain-blockscout: frontend references 8080 but service has [3000]
    ('korenet',         'korenet-akskoreneet-korechain-blockscout',          'korenet-akskoreneet-korechain-blockscout-frontend', 8080, 3000),
    # korenet/korenet-akskoreneet-korechain-blockscout-aliases: frontend references 8080 but service has [3000]
    ('korenet',         'korenet-akskoreneet-korechain-blockscout-aliases',  'korenet-akskoreneet-korechain-blockscout-frontend', 8080, 3000),
]

fixed = 0
skipped = 0
errors = 0

for (ns, ing_name, svc_filter, old_port, new_port) in FIXES:
    # Get current ingress
    r = subprocess.run([k, 'get', 'ingress', ing_name, '-n', ns, '-o', 'json'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(f'SKIP [{ns}] {ing_name}: not found — {r.stderr.strip()[:80]}')
        skipped += 1
        continue

    ing = json.loads(r.stdout)
    changed = False

    for rule in ing.get('spec', {}).get('rules', []):
        for path in rule.get('http', {}).get('paths', []):
            svc = path.get('backend', {}).get('service', {})
            if svc.get('name') == svc_filter:
                port_obj = svc.get('port', {})
                if port_obj.get('number') == old_port:
                    port_obj['number'] = new_port
                    changed = True

    if not changed:
        print(f'SKIP [{ns}] {ing_name} svc={svc_filter}: port {old_port} not found (already fixed?)')
        skipped += 1
        continue

    pf = os.path.join(os.environ.get('TEMP', '/tmp'), f'fix_ing_{ns}_{ing_name}_{svc_filter}.json')
    with open(pf, 'w') as f:
        json.dump(ing, f)

    r2 = subprocess.run([k, 'replace', '-f', pf], capture_output=True, text=True)
    if r2.returncode == 0:
        print(f'FIXED [{ns}] {ing_name} svc={svc_filter}: port {old_port} -> {new_port}')
        fixed += 1
    else:
        print(f'ERROR [{ns}] {ing_name}: {r2.stderr.strip()[:120]}')
        errors += 1

print(f'\nDone: {fixed} fixed | {skipped} skipped | {errors} errors')
