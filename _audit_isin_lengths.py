import json, collections

with open('registries/isin_registry.json', encoding='utf-8') as f:
    reg = json.load(f)
isins = list(reg['isins'].values())

print('=== ISIN length distribution ===')
c = collections.Counter(len(r['isin']) for r in isins if r.get('isin'))
for k in sorted(c):
    print('  len=%d: %d' % (k, c[k]))

bad = [r for r in isins if r.get('isin') and len(r['isin']) != 12]
print('\n=== BAD ISINs (not 12 chars) ===')
for r in bad:
    print('  isin=%s  len=%d  type=%s  issuer=%s' % (r['isin'], len(r['isin']), r.get('instrument_type'), r.get('issuer')))

print('\n=== CUSIP length distribution ===')
cc = collections.Counter(len(r['cusip']) for r in isins if r.get('cusip'))
for k in sorted(cc):
    print('  len=%d: %d' % (k, cc[k]))
bad_cusip = [r for r in isins if r.get('cusip') and len(r['cusip']) != 9]
print('BAD CUSIPs (not 9 chars):')
for r in bad_cusip:
    print('  cusip=%s  len=%d  isin=%s' % (r['cusip'], len(r['cusip']), r['isin']))

print('\n=== CINS length distribution ===')
cn = collections.Counter(len(r['cins']) for r in isins if r.get('cins'))
for k in sorted(cn):
    print('  len=%d: %d' % (k, cn[k]))
bad_cins = [r for r in isins if r.get('cins') and len(r['cins']) != 9]
print('BAD CINS (not 9 chars):')
for r in bad_cins:
    print('  cins=%s  len=%d  isin=%s' % (r['cins'], len(r['cins']), r['isin']))

# Also audit proof artifact
print('\n=== PROOF ARTIFACT audit ===')
with open('artifacts/isin_registration_proof_20260424T121636Z.json', encoding='utf-8') as f:
    proof = json.load(f)
records = proof.get('records', [])
print('Proof records: %d' % len(records))
pc = collections.Counter(len(r['isin']) for r in records if r.get('isin'))
print('ISIN lengths in proof:')
for k in sorted(pc):
    print('  len=%d: %d' % (k, pc[k]))
bad_proof = [r for r in records if r.get('isin') and len(r['isin']) != 12]
for r in bad_proof:
    si = r.get('searchable_identifiers', {})
    print('  BAD ISIN in proof: %s  len=%d' % (r['isin'], len(r['isin'])))
