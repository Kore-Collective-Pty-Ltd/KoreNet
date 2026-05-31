"""Trigger import directly inside the pod, bypassing nginx timeout"""
import urllib.request, json

req = urllib.request.Request(
    'http://localhost:8080/api/import/korenet',
    data=b'{}',
    headers={'Content-Type': 'application/json'},
    method='POST'
)
print("Triggering /api/import/korenet ...")
try:
    with urllib.request.urlopen(req, timeout=270) as resp:
        body = resp.read().decode()
        data = json.loads(body)
        print(f"\nImport complete:")
        print(f"  imported_beneficiaries : {data.get('imported_beneficiaries', 'KEY_MISSING')}")
        print(f"  imported_payments      : {data.get('imported_payments', 'KEY_MISSING')}")
        print(f"  imported_instruments   : {data.get('imported_instruments', 'KEY_MISSING')}")
        print(f"  status                 : {data.get('status')}")
        print(f"  as_at                  : {data.get('as_at')}")
        errors = data.get('errors', [])
        print(f"  errors                 : {len(errors) if isinstance(errors, list) else errors}")
        if errors:
            for e in (errors[:10] if isinstance(errors, list) else []):
                print(f"    - {e}")
except Exception as e:
    print(f"FAILED: {e}")
    import sys; sys.exit(1)
