import json, sys

d = json.load(sys.stdin)
targets = ['api.korenet.cloud', 'vault.korenet.cloud', 'koreoracle.korenet.cloud']

for item in d['items']:
    rules = item.get('spec', {}).get('rules', [])
    for r in rules:
        host = r.get('host', '')
        if host in targets:
            ns = item['metadata']['namespace']
            nm = item['metadata']['name']
            ann = item['metadata'].get('annotations', {})
            tls = item.get('spec', {}).get('tls', [])
            auth_tls = {k: v for k, v in ann.items() if 'auth-tls' in k or 'client' in k.lower() or 'ssl' in k.lower() or 'cert' in k.lower()}
            print(f"\n=== {host} ({ns}/{nm}) ===")
            tls_names = [t.get("secretName") for t in tls]
            print(f"  TLS secrets: {tls_names}")
            if auth_tls:
                print("  mTLS annotations:")
                for k, v in sorted(auth_tls.items()):
                    print(f"    {k}: {v}")
            else:
                print("  No mTLS annotations")
