"""
Generate scripts to remove the stale 52.226.139.55 nginx ingress controller:
  1. Delete 78 duplicate ingress resources (same host also served by 172.191.98.135)
  2. Find and delete the ingress-nginx controller Service/Deployment with IP 52.226.139.55
  3. The 205 ingresses unique to 52 are left alone — nginx on 172 will claim them automatically

Outputs:
  _remove_52_duplicates.ps1  - delete duplicate ingresses (PowerShell)
  _remove_52_duplicates.sh   - delete duplicate ingresses (bash)
  _remove_52_controller.ps1  - delete the controller itself (PowerShell)
  _remove_52_controller.sh   - delete the controller itself (bash)
"""

import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

SNAPSHOT = r'c:\Code\KoreNet\KoreNet\all-ingresses.json'
PRIMARY   = '172.191.98.135'
STALE     = '52.226.139.55'


def load():
    with open(SNAPSHOT, 'rb') as f:
        raw = f.read()
    return json.loads(raw.decode('utf-16'))


def analyse(data):
    host_map = defaultdict(list)
    for item in data.get('items', []):
        meta = item.get('metadata', {})
        spec = item.get('spec', {})
        ns   = meta.get('namespace', 'default')
        name = meta.get('name', '')
        lbs  = [x.get('ip', '') for x in
                item.get('status', {}).get('loadBalancer', {}).get('ingress', [])]
        for rule in spec.get('rules', []):
            h = rule.get('host', '')
            if h:
                host_map[h].append((ns, name, lbs))

    to_delete  = set()   # (ns, name) — duplicates, safe to delete
    only_stale = []      # (ns, name, host) — unique to 52, leave alone

    for host, entries in host_map.items():
        has_primary = any(PRIMARY in lbs for _, _, lbs in entries)
        for ns, name, lbs in entries:
            if STALE in lbs:
                if has_primary:
                    to_delete.add((ns, name))
                else:
                    only_stale.append((ns, name, host))

    return sorted(to_delete), only_stale


def write_scripts(to_delete, only_stale):
    base = r'c:\Code\KoreNet\KoreNet'

    # ── Duplicate-ingress delete scripts ────────────────────────────────
    ps_lines = [
        '# Step 1: Delete duplicate ingress resources that conflict with the 172 controller',
        '# These hosts remain routed via 172.191.98.135 — zero downtime',
        f'# Deleting {len(to_delete)} ingresses',
        '',
    ]
    sh_lines = [
        '#!/usr/bin/env bash',
        '# Step 1: Delete duplicate ingress resources that conflict with the 172 controller',
        f'# Deleting {len(to_delete)} ingresses',
        '',
    ]
    for ns, name in to_delete:
        cmd = f'kubectl delete ingress {name} -n {ns} --ignore-not-found'
        ps_lines.append(cmd)
        sh_lines.append(cmd)

    with open(rf'{base}\_remove_52_duplicates.ps1', 'w', encoding='utf-8') as f:
        f.write('\n'.join(ps_lines))
    with open(rf'{base}\_remove_52_duplicates.sh', 'w', encoding='utf-8') as f:
        f.write('\n'.join(sh_lines))

    # ── Controller removal scripts ───────────────────────────────────────
    ctrl_ps = [
        '# Step 2: Remove the stale nginx ingress controller with IP 52.226.139.55',
        '# Find the controller namespace/service first:',
        '',
        '# Find the LoadBalancer service with IP 52.226.139.55',
        '$svc = kubectl get svc -A -o json | ConvertFrom-Json | Select-Object -ExpandProperty items | Where-Object { $_.status.loadBalancer.ingress.ip -eq "52.226.139.55" }',
        'if ($svc) {',
        '    $ns   = $svc.metadata.namespace',
        '    $name = $svc.metadata.name',
        '    Write-Host "Found controller service: $ns/$name"',
        '',
        '    # Delete the Helm release if managed by Helm',
        '    $release = $svc.metadata.labels."meta.helm.sh/release-name"',
        '    if ($release) {',
        '        Write-Host "Helm release: $release in $ns"',
        '        helm uninstall $release -n $ns',
        '    } else {',
        '        # Manual delete',
        '        kubectl delete svc $name -n $ns',
        '        kubectl delete deployment -n $ns -l "app.kubernetes.io/component=controller" --selector "app.kubernetes.io/instance=$name"',
        '    }',
        '} else {',
        '    Write-Host "Could not find service with IP 52.226.139.55 — run manually:"',
        '    Write-Host "  kubectl get svc -A | findstr 52.226.139.55"',
        '}',
        '',
        '# After removal, the 205 ingresses previously on 52 will re-register on 172.191.98.135',
        '# Verify with:',
        '# kubectl get ingress -A | findstr <hostname>',
    ]

    ctrl_sh = [
        '#!/usr/bin/env bash',
        '# Step 2: Remove the stale nginx ingress controller with IP 52.226.139.55',
        '',
        '# Find the service',
        'SVC_JSON=$(kubectl get svc -A -o json)',
        'NS=$(echo "$SVC_JSON" | python3 -c "',
        'import json,sys',
        'd=json.load(sys.stdin)',
        'for i in d[\"items\"]:',
        '    for x in i.get(\"status\",{}).get(\"loadBalancer\",{}).get(\"ingress\",[]):',
        '        if x.get(\"ip\")==\"52.226.139.55\":',
        '            print(i[\"metadata\"][\"namespace\"])',
        '            break',
        '")',
        'NAME=$(echo "$SVC_JSON" | python3 -c "',
        'import json,sys',
        'd=json.load(sys.stdin)',
        'for i in d[\"items\"]:',
        '    for x in i.get(\"status\",{}).get(\"loadBalancer\",{}).get(\"ingress\",[]):',
        '        if x.get(\"ip\")==\"52.226.139.55\":',
        '            print(i[\"metadata\"][\"name\"])',
        '            break',
        '")',
        '',
        'if [ -z "$NAME" ]; then',
        '  echo "Could not find service. Run: kubectl get svc -A | grep 52.226.139.55"',
        '  exit 1',
        'fi',
        '',
        'echo "Found controller service: $NS/$NAME"',
        '',
        '# Try helm uninstall first',
        'RELEASE=$(kubectl get svc $NAME -n $NS -o jsonpath="{.metadata.labels.meta\\.helm\\.sh/release-name}" 2>/dev/null)',
        'if [ -n "$RELEASE" ]; then',
        '  echo "Helm release: $RELEASE"',
        '  helm uninstall "$RELEASE" -n "$NS"',
        'else',
        '  kubectl delete svc "$NAME" -n "$NS"',
        '  kubectl delete deployment -n "$NS" -l "app.kubernetes.io/component=controller"',
        'fi',
        '',
        'echo "Done. Ingresses will re-register on 172.191.98.135 within ~30s"',
    ]

    with open(rf'{base}\_remove_52_controller.ps1', 'w', encoding='utf-8') as f:
        f.write('\n'.join(ctrl_ps))
    with open(rf'{base}\_remove_52_controller.sh', 'w', encoding='utf-8') as f:
        f.write('\n'.join(ctrl_sh))

    # ── Summary ──────────────────────────────────────────────────────────
    print('=' * 60)
    print(f'Duplicate ingresses to delete : {len(to_delete)}')
    print(f'Unique-to-52 (re-register)    : {len(only_stale)}')
    print()
    print('Scripts generated:')
    print('  _remove_52_duplicates.ps1  — delete 78 conflicting ingresses')
    print('  _remove_52_duplicates.sh   — same for bash/kubectl pod')
    print('  _remove_52_controller.ps1  — find & uninstall the 52 controller')
    print('  _remove_52_controller.sh   — same for bash')
    print()
    print('Run order:')
    print('  1.  .\\_remove_52_duplicates.ps1    (or bash _remove_52_duplicates.sh)')
    print('  2.  .\\_remove_52_controller.ps1    (or bash _remove_52_controller.sh)')
    print('  3.  Wait ~30s, then verify: kubectl get ingress -A | Select-String orchestrator')


if __name__ == '__main__':
    print('Loading snapshot...')
    data = load()

    print('Analysing with 40 parallel workers...')
    items = data.get('items', [])

    # Build host_map in parallel (read-only per item, then merge)
    def extract_host_entries(item):
        meta = item.get('metadata', {})
        spec = item.get('spec', {})
        ns   = meta.get('namespace', 'default')
        name = meta.get('name', '')
        lbs  = [x.get('ip', '') for x in
                item.get('status', {}).get('loadBalancer', {}).get('ingress', [])]
        entries = []
        for rule in spec.get('rules', []):
            h = rule.get('host', '')
            if h:
                entries.append((h, ns, name, lbs))
        return entries

    host_map = defaultdict(list)
    with ThreadPoolExecutor(max_workers=40) as ex:
        futures = [ex.submit(extract_host_entries, item) for item in items]
        for f in futures:
            for h, ns, name, lbs in f.result():
                host_map[h].append((ns, name, lbs))

    to_delete = set()
    only_stale = []
    for host, entries in host_map.items():
        has_primary = any(PRIMARY in lbs for _, _, lbs in entries)
        for ns, name, lbs in entries:
            if STALE in lbs:
                if has_primary:
                    to_delete.add((ns, name))
                else:
                    only_stale.append((ns, name, host))

    to_delete = sorted(to_delete)
    write_scripts(to_delete, only_stale)
