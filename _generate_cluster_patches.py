"""
Read all-ingresses.json (live cluster snapshot), find every Ingress missing
ssl-redirect / force-ssl-redirect / configuration-snippet security headers,
and generate:
  - _cluster_patches/<namespace>__<name>.json  (kubectl patch payload)
  - _apply_cluster_patches.ps1                (PowerShell apply script)
  - _apply_cluster_patches.sh                 (bash apply script)

Run 40 files in parallel.
"""

import os
import json
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed

SNAPSHOT_FILE = r'c:\Code\KoreNet\KoreNet\all-ingresses.json'
OUT_DIR = r'c:\Code\KoreNet\KoreNet\_cluster_patches'

REQUIRED_ANNOTATIONS = {
    'nginx.ingress.kubernetes.io/ssl-redirect': '"true"',
    'nginx.ingress.kubernetes.io/force-ssl-redirect': '"true"',
}

SNIPPET_VALUE = (
    'more_set_headers "Strict-Transport-Security: max-age=63072000; includeSubDomains; preload";\n'
    'more_set_headers "X-Frame-Options: SAMEORIGIN";\n'
    'more_set_headers "X-Content-Type-Options: nosniff";\n'
    'more_set_headers "Referrer-Policy: strict-origin-when-cross-origin";\n'
    'more_set_headers "X-XSS-Protection: 1; mode=block";\n'
)


def load_snapshot():
    with open(SNAPSHOT_FILE, 'rb') as f:
        raw = f.read()
    # Strip UTF-16 BOM if present
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        content = raw.decode('utf-16')
    else:
        content = raw.decode('utf-8')
    return json.loads(content)


def needs_patch(annotations):
    if not annotations:
        return True
    if annotations.get('nginx.ingress.kubernetes.io/ssl-redirect', '').strip('"') != 'true':
        return True
    if annotations.get('nginx.ingress.kubernetes.io/force-ssl-redirect', '').strip('"') != 'true':
        return True
    if 'nginx.ingress.kubernetes.io/configuration-snippet' not in annotations:
        return True
    snippet = annotations.get('nginx.ingress.kubernetes.io/configuration-snippet', '')
    if 'Strict-Transport-Security' not in snippet:
        return True
    return False


def build_patch(annotations):
    """Build the annotation patch dict with only missing/wrong values."""
    patch_anns = {}
    if annotations.get('nginx.ingress.kubernetes.io/ssl-redirect', '').strip('"') != 'true':
        patch_anns['nginx.ingress.kubernetes.io/ssl-redirect'] = 'true'
    if annotations.get('nginx.ingress.kubernetes.io/force-ssl-redirect', '').strip('"') != 'true':
        patch_anns['nginx.ingress.kubernetes.io/force-ssl-redirect'] = 'true'
    existing_snippet = annotations.get('nginx.ingress.kubernetes.io/configuration-snippet', '')
    if 'Strict-Transport-Security' not in existing_snippet:
        patch_anns['nginx.ingress.kubernetes.io/configuration-snippet'] = SNIPPET_VALUE
    return patch_anns


def process_ingress(item):
    meta = item.get('metadata', {})
    name = meta.get('name', '')
    namespace = meta.get('namespace', 'default')
    annotations = meta.get('annotations') or {}

    if not needs_patch(annotations):
        return None, name, namespace

    patch_anns = build_patch(annotations)
    patch_payload = {
        'metadata': {
            'annotations': patch_anns
        }
    }

    safe_name = f'{namespace}__{name}'.replace('/', '_')
    patch_file = os.path.join(OUT_DIR, f'{safe_name}.json')
    with open(patch_file, 'w', encoding='utf-8') as f:
        json.dump(patch_payload, f, indent=2)

    return patch_file, name, namespace


def main():
    print('Loading live cluster snapshot...')
    data = load_snapshot()
    items = data.get('items', [])
    # Filter to Ingress kinds only
    ingresses = [i for i in items if i.get('kind') == 'Ingress']
    print(f'Found {len(ingresses)} Ingress resources in snapshot')

    if os.path.exists(OUT_DIR):
        shutil.rmtree(OUT_DIR)
    os.makedirs(OUT_DIR)

    patched = []
    already_ok = []
    errors = []

    print(f'Processing {len(ingresses)} ingresses with 40 parallel workers...\n')

    with ThreadPoolExecutor(max_workers=40) as executor:
        futures = {executor.submit(process_ingress, item): item for item in ingresses}
        for future in as_completed(futures):
            try:
                patch_file, name, namespace = future.result()
                if patch_file:
                    patched.append((namespace, name, patch_file))
                    print(f'[PATCH] {namespace}/{name}')
                else:
                    already_ok.append((namespace, name))
            except Exception as e:
                item = futures[future]
                n = item.get('metadata', {}).get('name', '?')
                ns = item.get('metadata', {}).get('namespace', '?')
                errors.append(f'{ns}/{n}: {e}')
                print(f'[ERROR] {ns}/{n}: {e}')

    # Generate PowerShell apply script
    ps_lines = ['# Apply security header patches to live cluster', '# Run: .\_apply_cluster_patches.ps1', '']
    for ns, name, pf in sorted(patched):
        rel = os.path.relpath(pf, r'c:\Code\KoreNet\KoreNet')
        ps_lines.append(f'kubectl patch ingress {name} -n {ns} --type merge --patch-file "{rel}"')
    ps_script = r'c:\Code\KoreNet\KoreNet\_apply_cluster_patches.ps1'
    with open(ps_script, 'w', encoding='utf-8') as f:
        f.write('\n'.join(ps_lines))

    # Generate bash apply script
    sh_lines = ['#!/usr/bin/env bash', '# Apply security header patches to live cluster', '# Run: bash _apply_cluster_patches.sh', '']
    for ns, name, pf in sorted(patched):
        rel = os.path.relpath(pf, r'c:\Code\KoreNet\KoreNet').replace('\\', '/')
        sh_lines.append(f'kubectl patch ingress {name} -n {ns} --type merge --patch-file "{rel}"')
    sh_script = r'c:\Code\KoreNet\KoreNet\_apply_cluster_patches.sh'
    with open(sh_script, 'w', encoding='utf-8') as f:
        f.write('\n'.join(sh_lines))

    print()
    print('=' * 60)
    print(f'Needs patch : {len(patched)}')
    print(f'Already OK  : {len(already_ok)}')
    print(f'Errors      : {len(errors)}')
    print(f'Total       : {len(ingresses)}')
    print()
    print(f'Patch JSONs  -> {OUT_DIR}')
    print(f'PS script    -> _apply_cluster_patches.ps1')
    print(f'Bash script  -> _apply_cluster_patches.sh')
    print()
    print('When kubectl access is restored, run:')
    print('  .\_apply_cluster_patches.ps1')


if __name__ == '__main__':
    main()
