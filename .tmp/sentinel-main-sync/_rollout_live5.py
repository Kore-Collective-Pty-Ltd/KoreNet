"""Roll all korenet-api:20260510-live4 deployments in korenet namespace to live5.
Skips korenet-akskoreneet-korecrm (live4+ incompatible).
"""
import subprocess, json, sys

KUBECTL = r'C:\Users\BryanMaiden\kubectl.exe'
OLD_TAG = 'korenetsacr.azurecr.io/korenet-api:20260510-live4'
NEW_TAG = 'korenetsacr.azurecr.io/korenet-api:20260510-live5'
SKIP = {'korenet-akskoreneet-korecrm'}
NS = 'korenet'

result = subprocess.run([KUBECTL, 'get', 'deployments', '-n', NS, '-o', 'json'],
                        capture_output=True, text=True, encoding='utf-8')
deploys = json.loads(result.stdout)['items']

updated = skipped = notfound = errors = 0
for d in deploys:
    name = d['metadata']['name']
    containers = d.get('spec', {}).get('template', {}).get('spec', {}).get('containers', [])
    has_live4 = any(c.get('image') == OLD_TAG for c in containers)
    if not has_live4:
        notfound += 1
        continue
    if name in SKIP:
        print(f'  SKIP (pinned): {name}')
        skipped += 1
        continue
    # set-image for every container that matches
    for c in containers:
        if c.get('image') == OLD_TAG:
            cname = c['name']
            r = subprocess.run(
                [KUBECTL, 'set', 'image', f'deployment/{name}', f'{cname}={NEW_TAG}', '-n', NS],
                capture_output=True, text=True, encoding='utf-8'
            )
            if r.returncode == 0:
                print(f'  OK: {name} ({cname})')
                updated += 1
            else:
                # Ignore the known env-var duplicate warning which exits 1
                if 'image updated' in (r.stdout + r.stderr):
                    print(f'  OK(warn): {name} ({cname})')
                    updated += 1
                else:
                    print(f'  ERR: {name}: {r.stderr.strip()[:80]}')
                    errors += 1

print(f'\nUpdated: {updated} | Skipped(pinned): {skipped} | No-live4: {notfound} | Errors: {errors}')
