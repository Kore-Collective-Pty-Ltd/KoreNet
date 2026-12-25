export function sanitizedRunbookReason(stdoutTail: string): string {
  try {
    const payload = JSON.parse(stdoutTail) as Record<string, unknown>;
    if (typeof payload['reason'] !== 'string') return 'diagnostic-unavailable';
    return payload['reason'].replace(/[\u0000-\u001f\u007f]/g, ' ').slice(0, 500);
  } catch {
    return 'diagnostic-unavailable';
  }
}
