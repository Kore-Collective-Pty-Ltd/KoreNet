export type ApprovalHandoff = { kind: 'none' } | { kind: 'invalid' } | { kind: 'exact'; requestId: string };

export function parseApprovalHandoff(search: string): ApprovalHandoff {
  const ids = new URLSearchParams(search).getAll('requestId');
  if (ids.length === 0) return { kind: 'none' };
  const id = ids[0];
  if (ids.length !== 1 || id.length === 0 || id.length > 200 || id.trim() !== id ||
      Array.from(id).some(char => char.charCodeAt(0) < 32 || char.charCodeAt(0) === 127)) return { kind: 'invalid' };
  return { kind: 'exact', requestId: id };
}

export function approvalQueuePath(handoff: ApprovalHandoff): string {
  if (handoff.kind === 'invalid') throw new Error('Invalid exact approval request link.');
  if (handoff.kind === 'none') return '/api/v1/approvals/queue?limit=100';
  return '/api/v1/approvals/assigned?requestId=' + encodeURIComponent(handoff.requestId);
}

export function isExactQueueResponse(items: unknown, handoff: ApprovalHandoff): boolean {
  if (!Array.isArray(items) || handoff.kind === 'invalid') return false;
  if (handoff.kind === 'none') return true;
  return items.length === 1 && items[0] !== null && typeof items[0] === 'object' &&
    items[0].id === handoff.requestId && items[0].requestId === handoff.requestId;
}

// This enforces routing scope only; the owning API still authorizes each vote.
export function matchesHandoff(requestId: string, handoff: ApprovalHandoff): boolean {
  return handoff.kind === 'none' || (handoff.kind === 'exact' && requestId === handoff.requestId);
}
