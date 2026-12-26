#!/usr/bin/env python3
"""Generate the canonical korenet-api image manifest from live cluster state.

Usage: kubectl get deploy -A -o json > .tmp_deploys.json && python Scripts/generate_image_manifest.py
Writes config/images/canonical-korenet-api-manifest.json
"""
import json
import re
import datetime

CRITICAL = re.compile(r'settlement|clearing|authority|finality|atomic|escrow|ledger|treasury|bank|vault', re.I)
CONNECTOR = re.compile(r'connector|bridge|tzshim|gateway-(?!of)|-bank-|sn-bank|acb|afra|asw|csob|sgbd|efg|adcb|dib|eib|enbd|investec|standardbank|capitec|absa|fnb|nedbank|jpm|deutsche|hsbc|barclays', re.I)
API_SURFACE = re.compile(r'korenet-api|korenet-akskoreneet-korenet-api|umbrella-korenet-api', re.I)


def classify(name):
    if API_SURFACE.search(name):
        return 'central-api'
    if CONNECTOR.search(name):
        return 'bank-connector'
    if CRITICAL.search(name):
        return 'settlement-critical'
    return 'base-dependent'


def main():
    d = json.load(open('.tmp_deploys.json'))
    images = {}
    for it in d['items']:
        ns, name = it['metadata']['namespace'], it['metadata']['name']
        replicas = it['spec'].get('replicas', 1)
        strat = it['spec'].get('strategy', {}).get('type', 'RollingUpdate')
        for c in it['spec']['template']['spec'].get('containers', []):
            img = c.get('image', '')
            if 'korenet-api' not in img and 'korenet/api' not in img:
                continue
            e = images.setdefault(img, {'consumers': [], 'replicas': 0})
            e['consumers'].append({'workload': f'{ns}/{name}',
                                   'class': classify(f'{ns}/{name}'),
                                   'replicas': replicas, 'strategy': strat})
            e['replicas'] += replicas

    out = {
        'generatedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'scope': 'korenet-api primary-image consumers, main cluster',
        'provenance': {
            'korenetsacr.azurecr.io/korenet-api:20261224-main-lickfix1': 'pipeline build-korenet-api-dc13.yml, manual dispatch, tag input; contains per-agent LICK validator repair; VALIDATED canonical for central API surfaces',
            'korenetsacr.azurecr.io/korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a': 'umbrella base image; verified live under korenet-api repo; pinned base for adopted workloads',
            'korenetsacr.azurecr.io/korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a': 'same digest, digest-only form',
        },
        'images': {k: {'consumerCount': len(v['consumers']),
                       'totalReplicas': v['replicas'],
                       'consumers': sorted(v['consumers'], key=lambda x: x['workload'])}
                   for k, v in sorted(images.items(), key=lambda kv: -kv[1]['replicas'])},
        'policy': 'see Scripts/validate_image_refs.py + .github/workflows/image-hygiene-guard.yml',
    }
    json.dump(out, open('config/images/canonical-korenet-api-manifest.json', 'w'), indent=2)
    print('images:', len(images), 'consumers:', sum(len(v['consumers']) for v in images.values()))


if __name__ == '__main__':
    main()
