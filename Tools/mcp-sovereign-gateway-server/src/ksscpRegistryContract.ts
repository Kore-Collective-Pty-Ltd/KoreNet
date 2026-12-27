/**
 * Validate every row of a canonical KSSCP export before projecting ACTIVE
 * members into Node Desk. Inactive rows still participate in identity
 * collision checks; malformed or ambiguous exports must fail closed.
 */
const memberStatuses = new Set(['ACTIVE', 'SUSPENDED', 'REVOKED', 'PENDING']);

function memberId(value: unknown, field: string): string {
  if (typeof value !== 'string' || !value.trim() || value.trim().length > 128) {
    throw new Error(`KSSCP member ${field} must be a nonempty string of at most 128 characters`);
  }
  return value.trim();
}

export function validateKsscpMemberRows(rows: unknown[]): Record<string, unknown>[] {
  const pairingIds = new Set<string>();
  const active: Record<string, unknown>[] = [];
  for (const raw of rows) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
      throw new Error('Invalid KSSCP member record');
    }
    const row = raw as Record<string, unknown>;
    const institutionId = memberId(row['institutionId'], 'institutionId');
    const pairingId = memberId(row['pairingId'], 'pairingId');
    if (pairingIds.has(pairingId)) {
      throw new Error('Duplicate KSSCP member pairingId');
    }
    pairingIds.add(pairingId);
    if (typeof row['status'] !== 'string' || !memberStatuses.has(row['status'])) {
      throw new Error('Invalid KSSCP member status');
    }
    if (typeof row['name'] !== 'string' || !row['name'].trim()) {
      throw new Error('KSSCP member name required');
    }
    for (const field of ['bankNodeId', 'bic', 'candidateBic']) {
      if (row[field] != null && typeof row[field] !== 'string') {
        throw new Error('Invalid KSSCP member identity field');
      }
    }
    if (row['status'] === 'ACTIVE') {
      active.push({ ...row, institutionId, pairingId });
    }
  }
  return active;
}
