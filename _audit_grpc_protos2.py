import json, re
from pathlib import Path

ROOT = Path(r'C:\Code\KoreNet\KoreNet')

with open('_grpc_audit_report.json') as f:
    report = json.load(f)

unimplemented = report['unimplemented_services']

results = {}
for svc in unimplemented:
    found_files = []
    for cs in ROOT.rglob('*.cs'):
        if 'archive' in str(cs): continue
        try:
            text = cs.read_text(encoding='utf-8', errors='replace')
        except: continue
        if re.search(rf'\b{re.escape(svc)}\b', text):
            found_files.append(str(cs.relative_to(ROOT)))
    results[svc] = found_files

truly_missing = {k: v for k, v in results.items() if not v}
partial = {k: v for k, v in results.items() if v}

print(f'Truly missing: {len(truly_missing)}')
for svc in truly_missing:
    print(f'  [TRULY MISSING] {svc}')

print()
print(f'Found references: {len(partial)}')
for svc, files in partial.items():
    print(f'  [REF FOUND] {svc}')
    for f in files[:2]:
        print(f'    {f}')
