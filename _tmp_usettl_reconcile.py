import json
import re
from datetime import datetime, timezone
from pathlib import Path

base = Path('Tools/mcp-sovereign-gateway-server/config/usettl')
pairing_dir = base / 'pairing-manifests'
envelopes_dir = base / 'envelopes'
members = {}
bics = {}

def norm(value):
    return str(value or '').strip().lower()

def remember(node_id, bic):
    b = str(bic or '').strip().upper()
    if re.fullmatch(r'[A-Z0-9]{8}([A-Z0-9]{3})?', b) and b not in bics:
        bics[b] = node_id

def read_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except Exception:
        return None

roots_path = base / 'member-bank-roots.json'
roots = read_json(roots_path) if roots_path.exists() else None
root_rows = roots.get('members', []) if isinstance(roots, dict) and isinstance(roots.get('members'), list) else []
for raw in root_rows:
    if not isinstance(raw, dict) or not raw.get('bankNodeId'):
        continue
    node_id = norm(raw.get('bankNodeId'))
    merged = dict(raw)
    merged['bankNodeId'] = node_id
    merged['_sources'] = {'member-bank-roots'}
    members[node_id] = merged
    remember(node_id, raw.get('bic'))

envelope_files = sorted(envelopes_dir.glob('*.json')) if envelopes_dir.exists() else []
for path in envelope_files:
    envelope = read_json(path)
    payload = envelope.get('payload') if isinstance(envelope, dict) else None
    member = payload.get('member') if isinstance(payload, dict) else None
    if not isinstance(member, dict) or not member.get('bankNodeId'):
        continue
    node_id = norm(member.get('bankNodeId'))
    existing = members.get(node_id, {'bankNodeId': node_id, '_sources': set()})
    merged = dict(existing)
    merged.update(member)
    merged['bankNodeId'] = node_id
    merged['_sources'] = set(existing.get('_sources', set())) | {'signed-member-envelope'}
    members[node_id] = merged
    remember(node_id, member.get('bic'))

def manifest_bic(manifest):
    tenant = str(manifest.get('bankTenantId') or '').strip().upper()
    if tenant.endswith('-TENANT'):
        bic = tenant[:-len('-TENANT')]
        if re.fullmatch(r'[A-Z0-9]{8}([A-Z0-9]{3})?', bic):
            return bic
    parts = str(manifest.get('pairingId') or '').strip().upper().split('-')
    bic = parts[1] if len(parts) > 1 and parts[0] == 'BAP' else ''
    return bic if re.fullmatch(r'[A-Z0-9]{8}([A-Z0-9]{3})?', bic) else None

now = datetime.now(timezone.utc).timestamp() * 1000
matched = {}
candidate_only = []
invalid = []
pairing_files = sorted(pairing_dir.glob('*.json')) if pairing_dir.exists() else []
for path in pairing_files:
    manifest = read_json(path)
    declared = norm(manifest.get('bankNodeId') if isinstance(manifest, dict) else None)
    pairing_id = str(manifest.get('pairingId') or '').strip() if isinstance(manifest, dict) else ''
    if not manifest or not declared:
        invalid.append({'file': path.name, 'reason': 'missing-or-malformed-bankNodeId'})
        continue
    if not pairing_id:
        invalid.append({'file': path.name, 'reason': 'missing-pairingId'})
        continue
    if str(manifest.get('revocationState') or '').lower() != 'active':
        invalid.append({'file': path.name, 'reason': 'not-active'})
        continue
    try:
        expires_at = datetime.fromisoformat(str(manifest.get('expiresAt')).replace('Z', '+00:00')).timestamp() * 1000
    except Exception:
        expires_at = 0
    if expires_at <= now:
        invalid.append({'file': path.name, 'reason': 'missing-or-expired-expiresAt'})
        continue
    bic = manifest_bic(manifest)
    canonical = declared if declared in members else bics.get(bic)
    entry = {
        'file': path.name,
        'declaredBankNodeId': declared,
        'canonicalBankNodeId': canonical,
        'pairingId': pairing_id,
        'bic': bic,
    }
    if canonical:
        matched.setdefault(canonical, []).append(entry)
    else:
        candidate_only.append(entry)

conflicted = {node: sorted({e['pairingId'] for e in entries}) for node, entries in matched.items() if len({e['pairingId'] for e in entries}) > 1}
source_counts = {
    'member-bank-roots': sum(1 for m in members.values() if 'member-bank-roots' in m.get('_sources', set())),
    'signed-member-envelope': sum(1 for m in members.values() if 'signed-member-envelope' in m.get('_sources', set())),
    'ksscp-trust-registry-export': 0,
}
result = {
    'memberCount': len(members),
    'ownerStatedCount': 89,
    'unprovenRelativeToOwnerStatement': 89 - len(members),
    'sourceCounts': source_counts,
    'memberIds': sorted(members),
    'pairingManifests': {
        'files': len(pairing_files),
        'matchedManifests': sum(len(v) for v in matched.values()),
        'matchedMembers': len(matched),
        'candidateOnly': len(candidate_only),
        'invalid': invalid,
        'conflictedMembers': conflicted,
    },
    'candidateOnly': sorted(candidate_only, key=lambda x: (x['declaredBankNodeId'], x['file'])),
}
print(json.dumps(result, indent=2))
